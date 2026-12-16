"""Test luật chơi. Không cần database hay mạng: chỉ tạo World và gọi thẳng các hàm."""
import time

import pytest

import config
from world import World


@pytest.fixture
def world():
    w = World()
    w.start()
    return w


@pytest.fixture
def player(world):
    p = world.add_player("p1", "Tester")
    p.update(x=0.5, z=4.5)          # đứng cạnh ô (0, 4)
    return p


def act(world, p, **msg):
    p["last_act"] = 0               # bỏ qua cooldown trong test
    return world.act(p["id"], msg)


def test_hoe_plant_water(world, player):
    assert act(world, player, action="hoe", x=0, z=4)[1] == "tilled"
    assert act(world, player, action="plant", crop="corn", x=0, z=4)[1] == "planted"
    assert act(world, player, action="water", x=0, z=4)[1] == "watered"
    assert world.tile_public(world.get_tile(0, 4))["wet"] is True


def test_cannot_plant_on_grass(world, player):
    ok, code, _ = act(world, player, action="plant", crop="corn", x=0, z=4)
    assert not ok and code == "need_empty_tilled"


def test_unknown_crop_rejected(world, player):
    act(world, player, action="hoe", x=0, z=4)
    assert act(world, player, action="plant", crop="dragonfruit", x=0, z=4)[1] == "unknown_crop"


def test_reach_is_checked_with_server_position(world, player):
    ok, code, _ = act(world, player, action="hoe", x=10, z=10)
    assert not ok and code == "too_far"


def test_cooldown(world, player):
    player["last_act"] = time.time()
    assert world.act("p1", {"action": "hoe", "x": 0, "z": 4})[1] == "too_fast"


def test_crop_grows_only_when_wet(world, player):
    act(world, player, action="hoe", x=0, z=4)
    act(world, player, action="plant", crop="corn", x=0, z=4)
    now = time.time()
    for s in range(60):                     # đất khô: không lớn
        world.tick(now + s)
    assert world.get_tile(0, 4)["crop"]["stage"] == 0
    world.get_tile(0, 4)["wet_until"] = now + 10_000
    for s in range(sum(world.content["crops"]["corn"]["stage_seconds"]) + 1):
        world.tick(now + s)
    assert world.get_tile(0, 4)["crop"]["stage"] == 3


def test_harvest_and_sell(world, player):
    act(world, player, action="hoe", x=0, z=4)
    act(world, player, action="plant", crop="corn", x=0, z=4)
    world.get_tile(0, 4)["crop"]["stage"] = 3
    assert act(world, player, action="harvest", x=0, z=4)[1] == "harvested"
    assert player["inv"] == {"corn": 1}
    player.update(x=3.0, z=2.5)            # tới thùng hàng
    ok, code, params = act(world, player, action="sell")
    assert ok and params["money"] == world.content["items"]["corn"]["price"]
    assert player["inv"] == {}


def test_move_is_clamped(world, player):
    world.move_player("p1", {"x": 100, "y": 1.7, "z": 4.5, "ry": 0})
    assert player["x"] <= 0.5 + config.MAX_STEP + 1e-9


def test_hour_wraps_every_day():
    assert World.hour(0) == 0
    assert World.hour(config.DAY_LENGTH / 2) == pytest.approx(12)
    assert World.hour(config.DAY_LENGTH) == 0
