"""Trồng trọt: cày, gieo, tưới, thu hoạch; cây lớn khi đất ẩm.
Số liệu từng loại cây nằm trong content/crops.json."""
import time

import config
from world import fail, ok


def setup(world):
    world.tile_actions.update(hoe=hoe, plant=plant, harvest=harvest, water=water)
    world.tickers.append(tick)


def max_stage(world, kind):
    return len(world.content["crops"][kind]["stage_seconds"])


# ---------------- Ngày 3 ----------------
def hoe(world, p, t, msg):
    if t["s"] == "grass":
        t["s"] = "tilled"
        world.put_tile(t)
        return ok("tilled")
    if t["crop"] is not None:          # sandbox: cuốc lên cây là phá cây
        t["crop"] = None
        world.put_tile(t)
        return ok("crop_destroyed")
    return fail("already_tilled")


def plant(world, p, t, msg):
    kind = str(msg.get("crop"))
    if kind not in world.content["crops"]:
        return fail("unknown_crop")
    if t["s"] != "tilled" or t["crop"] is not None:
        return fail("need_empty_tilled")
    t["crop"] = {"kind": kind, "stage": 0, "growth": 0.0}
    world.put_tile(t)
    return ok("planted", crop=kind)


def harvest(world, p, t, msg):
    c = t["crop"]
    if c is None or c["stage"] < max_stage(world, c["kind"]):
        return fail("nothing_to_harvest")
    t["crop"] = None
    for item, n in world.content["crops"][c["kind"]]["yield"].items():
        world.give(p, item, n)
    world.put_tile(t)
    return ok("harvested", crop=c["kind"])


# ---------------- Ngày 4 ----------------
def water(world, p, t, msg):
    if t["s"] != "tilled":
        return fail("water_needs_tilled")
    t["wet_until"] = time.time() + config.WET_SECONDS
    world.put_tile(t)
    return ok("watered")


def tick(world, now):
    """Mỗi giây: mưa làm ướt đất, đất khô dần, cây lớn khi đất ẩm."""
    for t in list(world.tiles.values()):
        if t["s"] != "tilled":
            continue
        if world.weather.get("rain"):
            t["wet_until"] = max(t["wet_until"], now + config.WET_SECONDS)
        wet = t["wet_until"] > now
        if wet != t.get("shown_wet", False):     # đổi ướt <-> khô thì báo client
            t["shown_wet"] = wet
            world.mark(t)
        c = t["crop"]
        if c and wet:
            stages = world.content["crops"][c["kind"]]["stage_seconds"]
            if c["stage"] < len(stages):
                c["growth"] += config.TICK_SIM
                if c["growth"] >= stages[c["stage"]]:
                    c["growth"] = 0.0
                    c["stage"] += 1
                    world.mark(t)
