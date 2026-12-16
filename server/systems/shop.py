"""Bán nông sản ở thùng hàng (shipping bin). Giá từng món nằm trong content/items.json."""
import config
from world import fail, ok


def setup(world):
    world.world_actions["sell"] = sell


def shop_pos():
    o = next(o for o in config.OBJECTS if o["kind"] == "shipping_bin")
    return o["x"], o["z"]


def sell(world, p, msg):
    if world.dist(p, *shop_pos()) > config.REACH:
        return fail("too_far_from_shop")
    prices = world.content["items"]
    earned = sold = 0
    for item, n in list(p["inv"].items()):
        price = prices.get(item, {}).get("price")
        if price and n > 0:
            earned += price * n
            sold += n
            del p["inv"][item]
    if sold == 0:
        return fail("nothing_to_sell")
    p["money"] += earned
    return ok("sold", count=sold, money=earned)
