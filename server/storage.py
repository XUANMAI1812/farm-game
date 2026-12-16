"""Lưu và nạp dữ liệu bằng PostgreSQL.
Các hàm ở đây chạy đồng bộ; server.py gọi chúng qua asyncio.to_thread để không chặn vòng lặp game."""
import json

from psycopg_pool import ConnectionPool

pool = None


def init(url):
    global pool
    pool = ConnectionPool(url, min_size=1, max_size=4, open=True)


# ---------------- Phòng ----------------
def room_exists(code):
    with pool.connection() as con:
        return con.execute("SELECT 1 FROM rooms WHERE code = %s", (code,)).fetchone() is not None


def create_room(code):
    with pool.connection() as con:
        con.execute("INSERT INTO rooms (code) VALUES (%s) ON CONFLICT DO NOTHING", (code,))


def load_room(code, world):
    with pool.connection() as con:
        for x, z, data in con.execute("SELECT x, z, data FROM tiles WHERE room_code = %s", (code,)):
            world.tiles[(x, z)] = data
        for animal_id, data in con.execute("SELECT id, data FROM animals WHERE room_code = %s", (code,)):
            world.animals[animal_id] = data
        row = con.execute("SELECT weather FROM rooms WHERE code = %s", (code,)).fetchone()
        if row and row[0]:
            world.weather.update(row[0])


def snapshot_room(world):
    """Chụp dữ liệu cần lưu thành chuỗi JSON. Gọi trong luồng game, trước khi chuyển sang luồng ghi DB,
    để luồng ghi không đọc dict đang bị game sửa dở."""
    return {
        "tiles": [(x, z, json.dumps(t)) for (x, z), t in world.tiles.items()],
        "animals": [(a["id"], json.dumps(a)) for a in world.animals.values()],
        "weather": json.dumps(world.weather),
    }


def save_room(code, snap):
    with pool.connection() as con, con.transaction():
        con.execute("DELETE FROM tiles WHERE room_code = %s", (code,))
        with con.cursor() as cur:
            cur.executemany("INSERT INTO tiles (room_code, x, z, data) VALUES (%s, %s, %s, %s::jsonb)",
                            [(code, x, z, d) for x, z, d in snap["tiles"]])
            con.execute("DELETE FROM animals WHERE room_code = %s", (code,))
            cur.executemany("INSERT INTO animals (room_code, id, data) VALUES (%s, %s, %s::jsonb)",
                            [(code, i, d) for i, d in snap["animals"]])
        con.execute("UPDATE rooms SET weather = %s::jsonb, saved_at = now() WHERE code = %s",
                    (snap["weather"], code))


# ---------------- Người chơi ----------------
def load_player(token):
    with pool.connection() as con:
        row = con.execute("SELECT name, inv, money FROM players WHERE token = %s", (token,)).fetchone()
    return {"name": row[0], "inv": row[1], "money": row[2]} if row else None


def save_player(token, name, inv, money):
    with pool.connection() as con:
        con.execute("""INSERT INTO players (token, name, inv, money) VALUES (%s, %s, %s::jsonb, %s)
                       ON CONFLICT (token) DO UPDATE
                       SET name = EXCLUDED.name, inv = EXCLUDED.inv, money = EXCLUDED.money, last_seen = now()""",
                    (token, name, json.dumps(inv), money))
