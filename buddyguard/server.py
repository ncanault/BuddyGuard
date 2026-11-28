"""Serveur web : interface de pilotage + WebSocket de commande des moteurs."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from pathlib import Path

from aiohttp import WSMsgType, web

from .config import Config
from .motors import Drive, make_driver
from .registry import Registry, RegistryError

log = logging.getLogger(__name__)

WEB_DIR = Path(__file__).parent / "web"
CONFIG = web.AppKey("config", Config)
DRIVE = web.AppKey("drive", Drive)
REGISTRY = web.AppKey("registry", Registry)


async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(WEB_DIR / "index.html")


async def api_config(request: web.Request) -> web.Response:
    config = request.app[CONFIG]
    return web.json_response(
        {"name": config.name, "videoPort": config.video_port, "videoPath": config.video_path},
        # Lu par l'interface d'un autre robot quand on pilote celui-ci depuis elle.
        headers={"Access-Control-Allow-Origin": "*"},
    )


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
                elif kind == "ping":
                    await ws.send_json({"t": "pong", "ts": data.get("ts")})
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


async def _lifecycle(app: web.Application):
    config = app[CONFIG]
    drive = Drive(make_driver(config), config.max_speed, config.deadman_seconds)
    app[DRIVE] = drive
    task = asyncio.create_task(_deadman_loop(drive))
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    drive.close()


def create_app(config: Config) -> web.Application:
    app = web.Application()
    app[CONFIG] = config
    app[REGISTRY] = Registry(config.data_dir / "robots.json")
    app.cleanup_ctx.append(_lifecycle)
    app.router.add_get("/", index)
    app.router.add_get("/api/config", api_config)
    app.router.add_get("/api/robots", robots_list)
    app.router.add_post("/api/robots", robots_add)
    app.router.add_delete("/api/robots/{robot_id}", robots_remove)
    app.router.add_get("/ws", ws_control)
    app.router.add_static("/static", WEB_DIR)
    return app
