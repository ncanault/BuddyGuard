"""Serveur web : interface de pilotage + WebSocket de commande des moteurs."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from pathlib import Path
from urllib.parse import parse_qs

from aiohttp import WSMsgType, web

from .auth import Auth, AuthError, LockedError
from .battery import Battery, make_sensor
from .config import Config
from .ledbar import LedBar, make_strip
from .motors import Drive, make_driver
from .stopbutton import StopButton, make_stop_button
from .registry import Registry, RegistryError

log = logging.getLogger(__name__)

WEB_DIR = Path(__file__).parent / "web"
CONFIG = web.AppKey("config", Config)
DRIVE = web.AppKey("drive", Drive)
REGISTRY = web.AppKey("registry", Registry)
AUTH = web.AppKey("auth", Auth)
# None tant qu'aucun module de mesure ne répond : l'interface n'affiche alors rien.
BATTERY = web.AppKey("battery", Battery | None)
STOP_BUTTON = web.AppKey("stop_button", StopButton | None)

# Appelés par l'interface d'un autre robot quand on pilote celui-ci depuis elle.
# Aucun cookie n'est utilisé : le jeton de session voyage dans un en-tête.
CORS_PATHS = {"/api/config", "/api/login", "/api/session", "/api/logout", "/api/battery"}
CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Max-Age": "600",
}
PUBLIC_PATHS = {"/", "/api/config", "/api/login", "/api/media-auth"}
LOOPBACK = {"127.0.0.1", "::1"}


def _token(request: web.Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:]
    # Un navigateur ne peut pas ajouter d'en-tête à un WebSocket.
    return request.query.get("token")


@web.middleware
async def guard(request: web.Request, handler):
    cors = CORS_HEADERS if request.path in CORS_PATHS else {}
    if cors and request.method == "OPTIONS":
        return web.Response(status=204, headers=cors)
    auth = request.app[AUTH]
    public = request.path in PUBLIC_PATHS or request.path.startswith("/static/")
    if auth.enabled and not public and not auth.check(_token(request)):
        return web.json_response({"error": "Connexion requise."}, status=401, headers=cors)
    response = await handler(request)
    if cors:
        response.headers.update(cors)
    return response


async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(WEB_DIR / "index.html")


async def api_config(request: web.Request) -> web.Response:
    config = request.app[CONFIG]
    return web.json_response(
        {
            "name": config.name,
            "videoPort": config.video_port,
            "videoPath": config.video_path,
            "authRequired": request.app[AUTH].enabled,
        }
    )


async def api_login(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        token, expires = request.app[AUTH].login(
            data.get("password", ""), data.get("code", ""), request.remote or ""
        )
    except LockedError as exc:
        return web.json_response(
            {"error": str(exc)}, status=429, headers={"Retry-After": str(exc.retry_after)}
        )
    except AuthError as exc:
        log.warning("connexion refusée : %s", request.remote)
        return web.json_response({"error": str(exc)}, status=401)
    except (json.JSONDecodeError, AttributeError):
        return web.json_response({"error": "Requête invalide."}, status=400)
    log.info("session ouverte : %s", request.remote)
    return web.json_response({"token": token, "expires": expires})


async def api_session(request: web.Request) -> web.Response:
    # Le garde a déjà vérifié le jeton : arriver ici veut dire qu'il est valable.
    return web.json_response({"ok": True})


async def api_logout(request: web.Request) -> web.Response:
    request.app[AUTH].logout(_token(request))
    return web.Response(status=204)


def _battery(app: web.Application) -> dict | None:
    battery = app.get(BATTERY)
    return battery.snapshot() if battery else None


async def api_battery(request: web.Request) -> web.Response:
    return web.json_response({"battery": _battery(request.app)})


async def media_auth(request: web.Request) -> web.Response:
    """Interrogé par MediaMTX avant de servir la vidéo (voir deploy/mediamtx.yml)."""
    if request.remote not in LOOPBACK:
        raise web.HTTPForbidden()
    auth = request.app[AUTH]
    if not auth.enabled:
        return web.Response(status=200)
    try:
        data = await request.json()
        # Le jeton arrive dans l'adresse du flux ; les versions récentes de
        # MediaMTX le transmettent aussi quand il est passé en en-tête.
        token = parse_qs(data.get("query") or "").get("token", [None])[0] or data.get("token")
        allowed = data.get("action") in ("read", "playback") and auth.check(token)
    except (json.JSONDecodeError, AttributeError):
        allowed = False
    return web.Response(status=200 if allowed else 401)


async def robots_list(request: web.Request) -> web.Response:
    local = {"id": "local", "name": request.app[CONFIG].name, "local": True}
    return web.json_response([local, *request.app[REGISTRY].list()])


async def robots_add(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise RegistryError("Requête invalide.")
        robot = request.app[REGISTRY].add(data.get("name"), data.get("host"), data.get("port", 8080))
    except json.JSONDecodeError:
        return web.json_response({"error": "Requête invalide."}, status=400)
    except RegistryError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    return web.json_response(robot, status=201)


async def robots_remove(request: web.Request) -> web.Response:
    if not request.app[REGISTRY].remove(request.match_info["robot_id"]):
        raise web.HTTPNotFound()
    return web.Response(status=204)


async def ws_control(request: web.Request) -> web.WebSocketResponse:
    ws = web.WebSocketResponse(heartbeat=5)
    await ws.prepare(request)
    drive = request.app[DRIVE]
    log.info("pilote connecté : %s", request.remote)
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
                kind = data.get("t")
                if kind == "drive":
                    drive.command(float(data["x"]), float(data["y"]))
                elif kind == "stop":
                    drive.stop()
                elif kind == "rearm":
                    # Refusé tant que le bouton est encore enfoncé.
                    button = request.app.get(STOP_BUTTON)
                    if not (button and button.pressed()):
                        drive.unlock()
                elif kind == "ping":
                    await ws.send_json(
                        {
                            "t": "pong",
                            "ts": data.get("ts"),
                            "battery": _battery(request.app),
                            "stopped": drive.locked,
                        }
                    )
            except (ValueError, TypeError, KeyError, AttributeError):
                log.debug("message ignoré : %r", msg.data)
    finally:
        # Toute déconnexion arrête le robot, quel que soit le nombre de pilotes.
        drive.stop()
        log.info("pilote déconnecté : %s", request.remote)
    return ws


async def _deadman_loop(drive: Drive) -> None:
    while True:
        await asyncio.sleep(0.1)
        drive.check_deadman()


async def _stop_button_loop(button: StopButton, drive: Drive) -> None:
    while True:
        if button.pressed():
            drive.lock()
        await asyncio.sleep(0.02)


async def _battery_loop(battery: Battery) -> None:
    while True:
        # La lecture I2C est courte mais bloquante : hors de la boucle principale.
        await asyncio.to_thread(battery.poll)
        await asyncio.sleep(1)


async def _ledbar_loop(bar: LedBar, battery: Battery) -> None:
    while True:
        await asyncio.to_thread(bar.update, battery.snapshot(), time.monotonic())
        await asyncio.sleep(0.1)


async def _lifecycle(app: web.Application):
    config = app[CONFIG]
    drive = Drive(make_driver(config), config.max_speed, config.deadman_seconds)
    app[DRIVE] = drive
    tasks = [asyncio.create_task(_deadman_loop(drive))]
    button = make_stop_button(config)
    app[STOP_BUTTON] = button
    if button:
        tasks.append(asyncio.create_task(_stop_button_loop(button, drive)))
    sensor = make_sensor(config)
    battery = Battery(sensor, config.battery_capacity_ah) if sensor else None
    app[BATTERY] = battery
    if battery:
        battery.poll()
        tasks.append(asyncio.create_task(_battery_loop(battery)))
    # Sans jauge, la barre n'aurait rien à afficher : elle n'est pas ouverte.
    strip = make_strip(config) if battery else None
    bar = LedBar(strip, config.led_bar_count, config.led_bar_brightness) if strip else None
    if bar and battery:
        tasks.append(asyncio.create_task(_ledbar_loop(bar, battery)))
    yield
    for task in tasks:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    drive.close()
    if button:
        button.close()
    if bar:
        bar.close()
    if battery:
        battery.close()


def create_app(config: Config) -> web.Application:
    app = web.Application(middlewares=[guard])
    app[CONFIG] = config
    app[AUTH] = Auth(config.data_dir / "auth.json", config.session_days)
    app[REGISTRY] = Registry(config.data_dir / "robots.json")
    app.cleanup_ctx.append(_lifecycle)
    app.router.add_get("/", index)
    app.router.add_get("/api/config", api_config)
    app.router.add_post("/api/login", api_login)
    app.router.add_get("/api/session", api_session)
    app.router.add_post("/api/logout", api_logout)
    app.router.add_get("/api/battery", api_battery)
    app.router.add_post("/api/media-auth", media_auth)
    app.router.add_get("/api/robots", robots_list)
    app.router.add_post("/api/robots", robots_add)
    app.router.add_delete("/api/robots/{robot_id}", robots_remove)
    app.router.add_get("/ws", ws_control)
    app.router.add_static("/static", WEB_DIR)
    return app
