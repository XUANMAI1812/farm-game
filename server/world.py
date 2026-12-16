"""Lõi thế giới: trạng thái chung + nơi các system đăng ký hành động và vòng lặp.

Thêm tính năng = viết một file trong systems/ có hàm setup(world), rồi thêm tên vào config.SYSTEMS.
"""
import importlib
import json
import math
import random
import time
from pathlib import Path

import config


def ok(code, **params):
    return True, code, params


def fail(code, **params):
    return False, code, params


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def load_content():
    folder = Path(__file__).parent / "content"
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")}


class World:
    def __init__(self):
        self.content = load_content()   # {"crops": {...}, "animals": {...}}
        self.tiles = {}                 # (x, z) -> dict, chỉ lưu ô khác cỏ
        self.players = {}               # id -> dict
        self.animals = {}               # id -> dict
        self.weather = {"rain": False}
        self.dirty_tiles = set()        # ô vừa đổi, chờ gửi cho client
        self.events = []                # tin nhắn chờ gửi cho mọi người

        # Chỗ để các system cắm vào
        self.tile_actions = {}          # action -> fn(world, player, tile, msg)
        self.animal_actions = {}        # action -> fn(world, player, animal, msg)
        self.world_actions = {}         # action -> fn(world, player, msg)
        self.tickers = []               # fn(world, now), mỗi TICK_SIM
        self.fast_tickers = []          # fn(world, dt), mỗi TICK_NET
        self.after_load = []            # fn(world), chạy sau khi nạp dữ liệu

        for name in config.SYSTEMS:
            importlib.import_module(f"systems.{name}").setup(self)

    def start(self):
        for fn in self.after_load:
            fn(self)

    # ---------------- Người chơi ----------------
    def add_player(self, pid, name, token=None, inv=None, money=0):
        self.players[pid] = {
            "id": pid, "name": name[:16] or "Farmer", "token": token,
            "x": random.uniform(-3, 3), "y": 1.7, "z": random.uniform(4, 7), "ry": 0.0,
            "inv": dict(inv or {}), "money": money, "last_act": 0.0,
        }
        return self.players[pid]

    def remove_player(self, pid):
        self.players.pop(pid, None)

    def move_player(self, pid, msg):
        p = self.players.get(pid)
        if p is None:
            return
        try:
            x, y, z, ry = (float(msg[k]) for k in ("x", "y", "z", "ry"))
        except (KeyError, TypeError, ValueError):
            return
        # Không tin client: mỗi gói chỉ cho đi tối đa MAX_STEP mét
        dx, dz = x - p["x"], z - p["z"]
        d = math.hypot(dx, dz)
        if d > config.MAX_STEP:
            dx, dz = dx / d * config.MAX_STEP, dz / d * config.MAX_STEP
        p["x"] = clamp(p["x"] + dx, -config.MAP_LIMIT, config.MAP_LIMIT)
        p["z"] = clamp(p["z"] + dz, -config.MAP_LIMIT, config.MAP_LIMIT)
        p["y"] = clamp(y, 0.0, 5.0)
        p["ry"] = ry

    def give(self, p, item, n=1):
        p["inv"][item] = p["inv"].get(item, 0) + n

    @staticmethod
    def hour(now=None):
        """Giờ trong game (0.0–24.0), tính từ đồng hồ thật nên mọi phòng, mọi server đều giống nhau."""
        now = time.time() if now is None else now
        return (now % config.DAY_LENGTH) / config.DAY_LENGTH * 24

    @staticmethod
    def dist(p, x, z):
        return math.hypot(p["x"] - x, p["z"] - z)

    # ---------------- Hành động: kiểm tra chung rồi chuyển cho system ----------------
    def act(self, pid, msg):
        """Trả về (ok, code, params). code là mã để client dịch, không phải câu chữ."""
        p = self.players.get(pid)
        if p is None:
            return fail("not_joined")
        now = time.time()
        if now - p["last_act"] < config.ACTION_COOLDOWN:
            return fail("too_fast")
        action = str(msg.get("action"))

        if action in self.tile_actions:
            try:
                x, z = int(msg["x"]), int(msg["z"])
            except (KeyError, TypeError, ValueError):
                return fail("bad_request")
            h = config.FARM_HALF
            if not (-h <= x < h and -h <= z < h):
                return fail("outside_farm")
            if self.dist(p, x + 0.5, z + 0.5) > config.REACH:
                return fail("too_far")
            p["last_act"] = now
            return self.tile_actions[action](self, p, self.get_tile(x, z), msg)

        if action in self.animal_actions:
            a = self.animals.get(str(msg.get("target")))
            if a is None:
                return fail("no_target")
            if self.dist(p, a["x"], a["z"]) > config.REACH:
                return fail("too_far")
            p["last_act"] = now
            return self.animal_actions[action](self, p, a, msg)

        if action in self.world_actions:
            p["last_act"] = now
            return self.world_actions[action](self, p, msg)

        return fail("unknown_action")

    # ---------------- Ô đất ----------------
    def get_tile(self, x, z):
        return self.tiles.get((x, z)) or {"x": x, "z": z, "s": "grass", "wet_until": 0.0, "crop": None}

    def put_tile(self, t):
        if t["s"] == "grass" and t["crop"] is None:
            self.tiles.pop((t["x"], t["z"]), None)
        else:
            self.tiles[(t["x"], t["z"])] = t
        self.mark(t)

    def mark(self, t):
        self.dirty_tiles.add((t["x"], t["z"]))

    def tile_public(self, t):
        c = t["crop"]
        crop = {"kind": c["kind"], "stage": c["stage"]} if c else None
        wet = t["s"] == "tilled" and t["wet_until"] > time.time()
        return {"x": t["x"], "z": t["z"], "s": t["s"], "wet": wet, "crop": crop}

    def pop_dirty_tiles(self):
        out = [self.tile_public(self.get_tile(x, z)) for x, z in self.dirty_tiles]
        self.dirty_tiles.clear()
        return out

    # ---------------- Gửi cho client ----------------
    def emit(self, msg):
        self.events.append(msg)

    def pop_events(self):
        out, self.events = self.events, []
        return out

    def player_list(self):
        return [{k: p[k] for k in ("id", "name", "x", "y", "z", "ry")} for p in self.players.values()]

    def animal_list(self):
        return [{"id": a["id"], "kind": a["kind"], "x": round(a["x"], 2), "z": round(a["z"], 2),
                 "hunger": round(a.get("hunger", 0)), "products": a.get("products", 0)}
                for a in self.animals.values()]

    def snapshot(self):
        return {"tiles": [self.tile_public(t) for t in self.tiles.values()],
                "animals": self.animal_list(), "weather": self.weather, "objects": config.OBJECTS}

    # ---------------- Vòng lặp ----------------
    def tick(self, now):
        for fn in self.tickers:
            fn(self, now)

    def tick_fast(self, dt):
        for fn in self.fast_tickers:
            fn(self, dt)
