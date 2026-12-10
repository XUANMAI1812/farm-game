"""Thời tiết. Tuần 1: người chơi bật/tắt mưa. Tuần 5 thay bằng chuỗi Markov tự chạy."""
from world import ok


def setup(world):
    world.world_actions["set_rain"] = set_rain


def set_rain(world, p, msg):
    world.weather["rain"] = bool(msg.get("on"))
    world.emit({"t": "weather", "weather": world.weather})
    return ok("rain_on" if world.weather["rain"] else "rain_off")
