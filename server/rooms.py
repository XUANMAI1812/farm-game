"""Phòng chơi: mỗi phòng là một World riêng cùng danh sách kết nối của nó."""
import random
import time

from world import World

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # bỏ 0/O, 1/I cho dễ đọc
CODE_LEN = 6


def new_code():
    return "".join(random.choice(ALPHABET) for _ in range(CODE_LEN))


def valid_code(code):
    return isinstance(code, str) and len(code) == CODE_LEN and all(c in ALPHABET for c in code)


class Room:
    def __init__(self, code):
        self.code = code
        self.world = World()
        self.clients = {}            # websocket -> id người chơi
        self.empty_since = time.monotonic()

    @property
    def online(self):
        return len(self.clients)
