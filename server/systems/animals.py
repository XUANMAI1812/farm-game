"""Chăn nuôi: con vật đi lại trong khu của nó, đói dần, cho sản phẩm khi no.
Số liệu từng loài nằm trong content/animals.json, con vật ban đầu trong config.SPAWNS."""
import math
import random

import config
from world import fail, ok


def setup(world):
    world.animal_actions.update(feed=feed, collect=collect)
    world.fast_tickers.append(tick)
    world.after_load.append(spawn)


def spawn(world):
    """Tạo con vật trong SPAWNS nếu chưa có (lần chạy đầu hoặc vừa thêm vào config)."""
    for s in config.SPAWNS:
        if s["id"] in world.animals:
            continue
        x0, x1, z0, z1 = s["area"]
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        world.animals[s["id"]] = {"id": s["id"], "kind": s["kind"], "area": s["area"],
                                  "x": cx, "z": cz, "tx": cx, "tz": cz,
                                  "hunger": 0.0, "products": 0, "timer": 0.0}


def tick(world, dt):
    for a in world.animals.values():
        spec = world.content["animals"][a["kind"]]
        a["hunger"] = min(100.0, a["hunger"] + spec["hunger_per_sec"] * dt)

        x0, x1, z0, z1 = a["area"]
        dx, dz = a["tx"] - a["x"], a["tz"] - a["z"]
        d = math.hypot(dx, dz)
        if d < 0.05:
            if random.random() < 0.02:            # trung bình ~5 giây chọn chỗ mới
                a["tx"], a["tz"] = random.uniform(x0, x1), random.uniform(z0, z1)
        else:
            step = min(d, spec["speed"] * dt)
            a["x"] += dx / d * step
            a["z"] += dz / d * step

        if a["hunger"] < 50 and a["products"] < spec["max_products"]:
            a["timer"] += dt
            if a["timer"] >= spec["product_seconds"]:
                a["timer"] = 0.0
                a["products"] += 1


def feed(world, p, a, msg):
    a["hunger"] = 0.0
    return ok("fed", animal=a["kind"])


def collect(world, p, a, msg):
    if a["products"] == 0:
        return fail("no_products", animal=a["kind"])
    item = world.content["animals"][a["kind"]]["product"]
    n = a["products"]
    world.give(p, item, n)
    a["products"] = 0
    return ok("collected", item=item, count=n)
