import pytest

from buddyguard.auth import TOTP_STEP, totp
from buddyguard.config import Config
from buddyguard.server import AUTH, create_app

pytest.importorskip("pytest_aiohttp")

PASSWORD = "correct horse battery"


@pytest.fixture
async def client(aiohttp_client, tmp_path):
    return await aiohttp_client(create_app(Config(driver="mock", data_dir=tmp_path)))


async def protect(client):
    import time

    auth = client.app[AUTH]
    secret, _ = auth.prepare(PASSWORD)
    step = int(time.time() // TOTP_STEP)
    assert auth.confirm(totp(secret, step - 1))
    response = await client.post("/api/login", json={"password": PASSWORD, "code": totp(secret, step)})
    assert response.status == 200
    return (await response.json())["token"]


async def test_open_until_configured(client):
    assert (await (await client.get("/api/config")).json())["authRequired"] is False
    assert (await client.get("/api/robots")).status == 200
    ws = await client.ws_connect("/ws")
    await ws.close()


async def test_protected_routes_need_a_session(client):
    token = await protect(client)
    bearer = {"Authorization": f"Bearer {token}"}

    assert (await (await client.get("/api/config")).json())["authRequired"] is True
    assert (await client.get("/")).status == 200
    assert (await client.get("/static/app.js")).status == 200
    assert (await client.get("/api/robots")).status == 401
    assert (await client.post("/api/robots", json={"host": "x"})).status == 401
    assert (await client.get("/api/session")).status == 401
    assert (await client.get("/ws")).status == 401

    assert (await client.get("/api/robots", headers=bearer)).status == 200
    assert (await client.get("/api/session", headers=bearer)).status == 200
    ws = await client.ws_connect(f"/ws?token={token}")
    await ws.send_json({"t": "ping", "ts": 1})
    assert (await ws.receive_json())["t"] == "pong"
    await ws.close()

    assert (await client.post("/api/logout", headers=bearer)).status == 204
    assert (await client.get("/api/robots", headers=bearer)).status == 401


async def test_wrong_login_is_refused_then_locked(client):
    await protect(client)
    for _ in range(5):
        response = await client.post("/api/login", json={"password": "faux", "code": "000000"})
        assert response.status == 401
    response = await client.post("/api/login", json={"password": "faux", "code": "000000"})
    assert response.status == 429
    assert "Retry-After" in response.headers


async def test_other_robots_can_log_in_across_origins(client):
    await protect(client)
    preflight = await client.options(
        "/api/login",
        headers={"Origin": "http://autre:8080", "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status == 204
    assert preflight.headers["Access-Control-Allow-Origin"] == "*"
    assert "Authorization" in preflight.headers["Access-Control-Allow-Headers"]
    refused = await client.get("/api/session", headers={"Origin": "http://autre:8080"})
    assert refused.status == 401
    assert refused.headers["Access-Control-Allow-Origin"] == "*"
    # La liste des robots, elle, n'est pas lisible depuis une autre origine.
    assert "Access-Control-Allow-Origin" not in (await client.get("/api/robots")).headers


async def test_video_gate(client):
    ask = {"action": "read", "path": "cam", "protocol": "webrtc", "query": ""}
    assert (await client.post("/api/media-auth", json=ask)).status == 200  # robot ouvert
    token = await protect(client)
    assert (await client.post("/api/media-auth", json=ask)).status == 401
    assert (await client.post("/api/media-auth", json={**ask, "query": "token=faux"})).status == 401
    assert (await client.post("/api/media-auth", json={**ask, "query": f"token={token}"})).status == 200
    publish = {**ask, "action": "publish", "query": f"token={token}"}
    assert (await client.post("/api/media-auth", json=publish)).status == 401


async def test_battery_hidden_without_sensor(client):
    assert (await (await client.get("/api/battery")).json()) == {"battery": None}
    ws = await client.ws_connect("/ws")
    await ws.send_json({"t": "ping", "ts": 1})
    assert (await ws.receive_json())["battery"] is None
    await ws.close()


async def test_battery_reported_and_protected(aiohttp_client, tmp_path):
    client = await aiohttp_client(
        create_app(Config(driver="mock", battery="mock", data_dir=tmp_path))
    )
    battery = (await (await client.get("/api/battery")).json())["battery"]
    assert battery["percent"] == 60 and battery["charging"] is False
    ws = await client.ws_connect("/ws")
    await ws.send_json({"t": "ping", "ts": 1})
    assert (await ws.receive_json())["battery"]["volts"] == 13.1
    await ws.close()

    token = await protect(client)
    assert (await client.get("/api/battery")).status == 401
    response = await client.get("/api/battery", headers={"Authorization": f"Bearer {token}"})
    assert response.status == 200


async def test_stop_button_blocks_driving_until_released_and_rearmed(aiohttp_client, tmp_path):
    import asyncio

    from buddyguard.server import DRIVE, STOP_BUTTON

    client = await aiohttp_client(
        create_app(Config(driver="mock", stop_button="mock", data_dir=tmp_path))
    )
    button, drive = client.app[STOP_BUTTON], client.app[DRIVE]
    ws = await client.ws_connect("/ws")

    async def stopped():
        await ws.send_json({"t": "ping", "ts": 1})
        return (await ws.receive_json())["stopped"]

    await ws.send_json({"t": "drive", "x": 0, "y": 1})
    assert await stopped() is False and drive.moving
    button.down = True
    await asyncio.sleep(0.1)
    assert await stopped() is True and not drive.moving
    await ws.send_json({"t": "rearm"})  # refusé : bouton encore enfoncé
    await ws.send_json({"t": "drive", "x": 0, "y": 1})
    assert await stopped() is True and not drive.moving
    button.down = False
    await asyncio.sleep(0.1)
    assert await stopped() is True  # relâcher ne suffit pas
    await ws.send_json({"t": "rearm"})
    await ws.send_json({"t": "drive", "x": 0, "y": 1})
    assert await stopped() is False and drive.moving
    await ws.close()
