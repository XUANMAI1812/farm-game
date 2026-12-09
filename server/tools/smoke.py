"""Test nhanh server tuần 1 bằng 2 client giả. Chạy trong server/ khi python server.py đang chạy:
    python tools/smoke.py join      # ngày 2: vào phòng, thấy nhau
    python tools/smoke.py farm      # ngày 3: cày, gieo, chặn gian lận
    python tools/smoke.py water     # ngày 4: tưới
    python tools/smoke.py animals   # ngày 5: cho gà ăn, nhặt trứng
    python tools/smoke.py weather   # ngày 6: bật/tắt mưa
    python tools/smoke.py all       # chạy hết
"""
import asyncio
import json
import math
import sys

from websockets.asyncio.client import connect

URL = "ws://localhost:8765"
PROTOCOL_VERSION = 1


class Bot:
    def __init__(self, ws, welcome):
        self.ws, self.id = ws, welcome["id"]
        self.x, self.z = welcome["spawn"]["x"], welcome["spawn"]["z"]
        self.state = {}

    @classmethod
    async def join(cls, name):
        ws = await connect(URL)
        await ws.send(json.dumps({"t": "hello", "v": PROTOCOL_VERSION, "name": name}))
        msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
        assert msg.get("t") == "welcome", f"chờ welcome, nhận {msg}"
        return cls(ws, msg)

    async def wait_for(self, t, check=lambda m: True, timeout=5):
        async def loop():
            while True:
                m = json.loads(await self.ws.recv())
                if m.get("t") == "state":
                    self.state = m
                if m.get("t") == t and check(m):
                    return m
        return await asyncio.wait_for(loop(), timeout)

    async def walk_to(self, x, z):
        while math.hypot(x - self.x, z - self.z) > 0.3:
            dx, dz = x - self.x, z - self.z
            d = math.hypot(dx, dz)
            step = min(d, 1.4)
            self.x += dx / d * step
            self.z += dz / d * step
            await self.ws.send(json.dumps({"t": "move", "x": self.x, "y": 1.7, "z": self.z, "ry": 0}))
            await asyncio.sleep(0.05)

    async def act(self, **msg):
        await asyncio.sleep(0.2)                       # chờ qua ACTION_COOLDOWN
        await self.ws.send(json.dumps({"t": "act", **msg}))
        return await self.wait_for("info")


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        raise SystemExit(1)


async def t_join():
    a, b = await Bot.join("smoke-a"), await Bot.join("smoke-b")
    st = await a.wait_for("state", lambda m: {b.id, a.id} <= {p["id"] for p in m["players"]})
    check("2 client cùng vào, state có cả 2 người", True)
    await b.walk_to(b.x + 1, b.z)
    await asyncio.sleep(0.3)
    st = await a.wait_for("state")
    pb = next(p for p in st["players"] if p["id"] == b.id)
    check("a thấy b di chuyển", abs(pb["x"] - b.x) < 0.01, pb)
    await b.ws.close()
    st = await a.wait_for("state", lambda m: b.id not in {p["id"] for p in m["players"]})
    check("b thoát, a không còn thấy b", True)
    await a.ws.close()


async def t_farm():
    a = await Bot.join("smoke-farm")
    await a.walk_to(0.5, 5.5)
    info = await a.act(action="hoe", x=0, z=5)
    check("cày ô (0,5)", info["code"] in ("tilled", "already_tilled", "crop_destroyed"), info)
    info = await a.act(action="plant", x=0, z=5, crop="corn")
    check("gieo bắp", info["code"] == "planted", info)
    info = await a.act(action="plant", x=0, z=5, crop="corn")
    check("gieo lần 2 bị từ chối", info["code"] == "need_empty_tilled", info)
    info = await a.act(action="hoe", x=15, z=15)
    check("ô ở xa bị từ chối (chống gian lận)", info["code"] == "too_far", info)
    info = await a.act(action="plant", x=0, z=5, crop="banana")
    check("loại cây lạ bị từ chối", info["code"] in ("unknown_crop", "need_empty_tilled"), info)
    await a.ws.close()


async def t_water():
    a = await Bot.join("smoke-water")
    await a.walk_to(1.5, 5.5)
    await a.act(action="hoe", x=1, z=5)
    info = await a.act(action="water", x=1, z=5)
    check("tưới ô đã cày", info["code"] == "watered", info)
    info = await a.act(action="water", x=2, z=7)
    check("tưới cỏ bị từ chối", info["code"] in ("water_needs_tilled", "too_far"), info)
    await a.ws.close()


async def t_animals():
    a = await Bot.join("smoke-animals")
    st = await a.wait_for("state", lambda m: m.get("animals"))
    check("state có con vật", bool(st["animals"]), st)
    target = st["animals"][0]
    for _ in range(40):                                   # con vật đi lại, đuổi theo
        st = await a.wait_for("state")
        target = next(x for x in st["animals"] if x["id"] == target["id"])
        if math.hypot(target["x"] - a.x, target["z"] - a.z) < 2.5:
            break
        await a.walk_to(target["x"], target["z"])
    info = await a.act(action="feed", target=target["id"])
    check("cho " + target["id"] + " ăn", info["code"] == "fed", info)
    info = await a.act(action="collect", target=target["id"])
    check("nhặt sản phẩm (chưa có thì báo no_products)", info["code"] in ("collected", "no_products"), info)
    await a.ws.close()


async def t_weather():
    a, b = await Bot.join("smoke-w1"), await Bot.join("smoke-w2")
    info = await a.act(action="set_rain", on=True)
    check("bật mưa", info["code"] == "rain_on", info)
    ev = await b.wait_for("weather")
    check("người kia nhận tin weather", ev["weather"].get("rain") is True, ev)
    info = await a.act(action="set_rain", on=False)
    check("tắt mưa", info["code"] == "rain_off", info)
    await a.ws.close()
    await b.ws.close()


TESTS = {"join": [t_join], "farm": [t_farm], "water": [t_water],
         "animals": [t_animals], "weather": [t_weather]}
TESTS["all"] = [f for k in ("join", "farm", "water", "animals", "weather") for f in TESTS[k]]

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "all"
    try:
        for fn in TESTS[name]:
            asyncio.run(fn())
    except (OSError, ConnectionError):
        sys.exit("FAIL không kết nối được ws://localhost:8765: server chưa chạy?")
    except asyncio.TimeoutError:
        sys.exit("FAIL server không trả lời trong 5 giây")
    print("ALL OK")
