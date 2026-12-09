"""Game server: WebSocket + vòng lặp mô phỏng. Chạy: python server.py"""
import asyncio
import json
import signal
import time
import uuid

from websockets.asyncio.server import broadcast, serve
from websockets.exceptions import ConnectionClosed

import config
import storage
from world import World

world = World()
clients = {}   # websocket -> id người chơi


def send_all(msg):
    if clients:
        broadcast(list(clients), json.dumps(msg))


async def send(ws, msg):
    try:
        await ws.send(json.dumps(msg))
    except ConnectionClosed:
        pass


def flush():
    """Gửi cho mọi người: các ô vừa đổi + sự kiện do system phát ra."""
    if world.dirty_tiles:
        send_all({"t": "tiles", "list": world.pop_dirty_tiles()})
    for msg in world.pop_events():
        send_all(msg)


# ---------------- Xử lý từng loại tin nhắn ----------------
async def on_move(ws, pid, msg):
    world.move_player(pid, msg)


async def on_act(ws, pid, msg):
    ok, code, params = world.act(pid, msg)
    flush()
    await send(ws, {"t": "info", "ok": ok, "code": code, "params": params})
    if ok:
        await send(ws, {"t": "inv", "inv": world.players[pid]["inv"]})


async def on_ping(ws, pid, msg):
    await send(ws, {"t": "pong", "c": msg.get("c")})


HANDLERS = {"move": on_move, "act": on_act, "ping": on_ping}   # thêm loại tin = thêm 1 dòng


async def handler(ws):
    pid = None
    try:
        hello = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        if hello.get("t") != "hello":
            return
        if hello.get("v") != config.PROTOCOL_VERSION:
            await send(ws, {"t": "error", "code": "version_mismatch"})
            return
        pid = uuid.uuid4().hex[:8]
        me = world.add_player(pid, str(hello.get("name", "")))
        clients[ws] = pid
        await send(ws, {"t": "welcome", "id": pid, "spawn": {"x": me["x"], "z": me["z"]},
                        "world": world.snapshot()})
        print(f"+ {pid} joined, {len(clients)} online")
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            fn = HANDLERS.get(msg.get("t"))
            if fn:
                await fn(ws, pid, msg)
    except (asyncio.TimeoutError, ValueError, AttributeError, ConnectionClosed):
        pass
    finally:
        clients.pop(ws, None)
        if pid:
            world.remove_player(pid)
            print(f"- {pid} left, {len(clients)} online")


# ---------------- Vòng lặp nền ----------------
async def net_loop():
    """10 lần/giây: di chuyển con vật, gửi vị trí mọi thứ đang động."""
    last = time.monotonic()
    while True:
        await asyncio.sleep(config.TICK_NET)
        now = time.monotonic()
        world.tick_fast(now - last)
        last = now
        send_all({"t": "state", "players": world.player_list(), "animals": world.animal_list()})


async def sim_loop():
    """1 lần/giây: các system mô phỏng (cây lớn, đất khô...)."""
    while True:
        await asyncio.sleep(config.TICK_SIM)
        world.tick(time.time())
        flush()


async def save_loop(con):
    while True:
        await asyncio.sleep(config.SAVE_EVERY)
        storage.save(con, world)


async def main():
    con = storage.open_db(config.DB_PATH)
    storage.load(con, world)
    world.start()

    loop = asyncio.get_running_loop()
    stop = loop.create_future()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: stop.done() or stop.set_result(None))
        except NotImplementedError:   # Windows: Ctrl+C vẫn dừng được, xem finally
            pass

    async with serve(handler, config.HOST, config.PORT, max_size=4096):
        print(f"Server on ws://{config.HOST}:{config.PORT}  systems={config.SYSTEMS}  (Ctrl+C to stop)")
        tasks = [asyncio.create_task(c) for c in (net_loop(), sim_loop(), save_loop(con))]
        try:
            await stop
        finally:
            for task in tasks:
                task.cancel()
            storage.save(con, world)
            con.close()
            print("World saved. Bye")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
