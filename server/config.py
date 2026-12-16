"""Cấu hình server. Số liệu của cây trồng, vật nuôi nằm trong content/*.json."""
import os

HOST = "0.0.0.0"
PORT = 8765
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://farm:farmdev@localhost:5432/farm")
PROTOCOL_VERSION = 2     # tuần 3: hello có thêm room và token

# Các module tính năng trong systems/, nạp theo thứ tự. Mỗi ngày thêm một module:
# ngày 3: "farming", ngày 5: "animals", ngày 6: "weather"
SYSTEMS = ["farming", "animals", "weather", "shop"]

TICK_NET = 0.1           # 10 lần/giây: gửi vị trí, di chuyển con vật
TICK_SIM = 1.0           # 1 lần/giây: mô phỏng cây, đất
SAVE_EVERY = 10          # lưu DB mỗi 10 giây
UNLOAD_AFTER = 60        # phòng trống quá 60 giây thì lưu rồi gỡ khỏi RAM
MAX_PLAYERS_PER_ROOM = 8

MAP_LIMIT = 30.0         # người chơi đi trong khoảng ±30 m
MAX_STEP = 1.5           # mỗi gói "move" đi tối đa 1.5 m (~15 m/s)
FARM_HALF = 16           # ô trồng được: x, z từ -16 đến 15
REACH = 3.5              # tầm với (m)
ACTION_COOLDOWN = 0.15   # giây tối thiểu giữa hai hành động
WET_SECONDS = 120        # tưới một lần, đất ẩm 2 phút
DAY_LENGTH = 24 * 60     # một ngày trong game = 24 phút thật (1 giờ game = 1 phút thật)

# Con vật có sẵn khi thế giới mới tạo. area = x0, x1, z0, z1 (vùng đi lại)
SPAWNS = [
    {"id": "chicken-1", "kind": "chicken", "area": [-14.0, -8.0, -14.0, -8.0]},
]
# Vật cố định trên bản đồ (giống nhau ở mọi phòng)
OBJECTS = [
    {"id": "shop", "kind": "shipping_bin", "x": 3.0, "z": 2.0},
]
