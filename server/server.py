"""Game server: WebSocket + nhiều phòng chơi + vòng lặp mô phỏng. Chạy: python server.py"""
import asyncio
import json
import signal
import time
import uuid

from websockets.asyncio.server import broadcast, serve
from websockets.exceptions import ConnectionClosed

import config
import storage
from migrate import migrate
from rooms import Room, new_code, valid_code

rooms = {}                   # mã phòng -> Room đang nạp trong RAM
room_lock = asyncio.Lock()   # tránh hai người cùng lúc nạp một phòng hai lần


def send_room(room, msg):
    if room.clients:
        broadcast(list(room.clients), json.dumps(msg))


async def send(ws, msg):
    try:
        await ws.send(json.dumps(msg))
    except ConnectionClosed:
        pass


def flush(room):
    """Gửi cho cả phòng: các ô vừa đổi + sự kiện do system phát ra."""
    w = room.world
    if w.dirty_tiles:
        send_room(room, {"t": "tiles", "list": w.pop_dirty_tiles()})
    for msg in w.pop_events():
        send_room(room, msg)


# ---------------- Phòng ----------------
async def get_room(code, create):
    async with room_lock:
        if code in rooms:
            return rooms[code]
        if not await asyncio.to_thread(storage.room_exists, code):
            if not create:
                return None
            await asyncio.to_thread(storage.create_room, code)
        room = Room(code)
        await asyncio.to_thread(storage.load_room, code, room.world)
        room.world.start()
        rooms[code] = room
        print(f"room {code} loaded ({len(rooms)} in memory)")
        return room


async def create_room():
    for _ in range(20):
        code = new_code()
        if code not in rooms and not await asyncio.to_thread(storage.room_exists, code):
            return await get_room(code, create=True)
    raise RuntimeError("không tạo được mã phòng mới")


async def save_room(room):
    snap = storage.snapshot_room(room.world)
    await asyncio.to_thread(storage.save_room, room.code, snap)


async def save_player(p):
    if p.get("token"):
        await asyncio.to_thread(storage.save_player, p["token"], p["name"], dict(p["inv"]), p["money"])


# ---------------- Xử lý từng loại tin nhắn ----------------
async def on_move(room, ws, pid, msg):
    room.world.move_player(pid, msg)


async def on_act(room, ws, pid, msg):
    ok, code, params = room.world.act(pid, msg)
    flush(room)
    await send(ws, {"t": "info", "ok": ok, "code": code, "params": params})
    if ok:
        p = room.world.players[pid]
        await send(ws, {"t": "inv", "inv": p["inv"], "money": p["money"]})


async def on_ping(room, ws, pid, msg):
    await send(ws, {"t": "pong", "c": msg.get("c"), "s": time.time()})


HANDLERS = {"move": on_move, "act": on_act, "ping": on_ping}   # thêm loại tin = thêm 1 dòng


async def join(ws, hello):
    """Xử lý tin hello: tìm hoặc tạo hồ sơ khách, tìm hoặc tạo phòng. Trả về (room, pid) hoặc None."""
    if hello.get("v") != config.PROTOCOL_VERSION:
        await send(ws, {"t": "error", "code": "version_mismatch"})
        return None

    token = hello.get("token")
    profile = None
    if isinstance(token, str) and len(token) == 32:
        profile = await asyncio.to_thread(storage.load_player, token)
    if profile is None:
        token = uuid.uuid4().hex
        profile = {"name": "Farmer", "inv": {}, "money": 0}
    name = str(hello.get("name") or "").strip()[:16]
    if name:
        profile["name"] = name

    code = str(hello.get("room") or "").upper()
    if code:
        room = await get_room(code, create=False) if valid_code(code) else None
        if room is None:
            await send(ws, {"t": "error", "code": "room_not_found"})
            return None
    else:
        room = await create_room()
    if room.online >= config.MAX_PLAYERS_PER_ROOM:
        await send(ws, {"t": "error", "code": "room_full"})
        return None

    pid = uuid.uuid4().hex[:8]
    me = room.world.add_player(pid, profile["name"], token=token, inv=profile["inv"], money=profile["money"])
    room.clients[ws] = pid
    await save_player(me)
    await send(ws, {"t": "welcome", "id": pid, "room": room.code, "token": token,
                    "spawn": {"x": me["x"], "z": me["z"]}, "inv": me["inv"], "money": me["money"],
                    "s": time.time(), "day_length": config.DAY_LENGTH,
                    "world": room.world.snapshot()})
    print(f"+ {pid} joined {room.code}, {room.online} online")
    return room, pid


async def handler(ws):
    room = pid = None
    try:
        hello = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        if hello.get("t") != "hello":
            return
        joined = await join(ws, hello)
        if joined is None:
            return
        room, pid = joined
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            fn = HANDLERS.get(msg.get("t"))
            if fn:
                await fn(room, ws, pid, msg)
    except (asyncio.TimeoutError, ValueError, AttributeError, ConnectionClosed):
        pass
    finally:
        if room and pid:
            room.clients.pop(ws, None)
            p = room.world.players.get(pid)
            if p:
                await save_player(p)
            room.world.remove_player(pid)
            if not room.clients:
                room.empty_since = time.monotonic()
            print(f"- {pid} left {room.code}, {room.online} online")


# ---------------- Vòng lặp nền ----------------
async def net_loop():
    """10 lần/giây: di chuyển con vật, gửi vị trí mọi thứ đang động, từng phòng một."""
    last = time.monotonic()
    while True:
        await asyncio.sleep(config.TICK_NET)
        now = time.monotonic()
        for room in list(rooms.values()):
            room.world.tick_fast(now - last)
            send_room(room, {"t": "state", "players": room.world.player_list(),
                             "animals": room.world.animal_list()})
        last = now


async def sim_loop():
    """1 lần/giây: các system mô phỏng (cây lớn, đất khô...)."""
    while True:
        await asyncio.sleep(config.TICK_SIM)
        for room in list(rooms.values()):
            room.world.tick(time.time())
            flush(room)


async def save_loop():
    """Lưu mọi phòng định kỳ; phòng trống lâu thì gỡ khỏi RAM để tiết kiệm bộ nhớ."""
    while True:
        await asyncio.sleep(config.SAVE_EVERY)
        for room in list(rooms.values()):
            await save_room(room)
            for p in list(room.world.players.values()):
                await save_player(p)
            if not room.clients and time.monotonic() - room.empty_since > config.UNLOAD_AFTER:
                rooms.pop(room.code, None)
                print(f"room {room.code} unloaded ({len(rooms)} in memory)")


async def main():
    await asyncio.to_thread(migrate, config.DATABASE_URL)
    storage.init(config.DATABASE_URL)

    loop = asyncio.get_running_loop()
    stop = loop.create_future()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: stop.done() or stop.set_result(None))
        except NotImplementedError:
            pass

    async with serve(handler, config.HOST, config.PORT, max_size=4096):
        print(f"Server on ws://{config.HOST}:{config.PORT}  systems={config.SYSTEMS}  (Ctrl+C to stop)")
        tasks = [asyncio.create_task(c) for c in (net_loop(), sim_loop(), save_loop())]
        try:
            await stop
        finally:
            for room in rooms.values():          # báo client: server khởi động lại, hãy tự kết nối lại
                send_room(room, {"t": "notice", "code": "server_restart"})
            for task in tasks:
                task.cancel()
    # Ra khỏi khối "async with serve": mọi kết nối đã đóng và handler đã lưu người chơi của nó.
    # Giờ mới lưu các phòng rồi đóng pool database.
    for room in list(rooms.values()):
        await save_room(room)
    storage.pool.close()
    print("All rooms saved. Bye")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
