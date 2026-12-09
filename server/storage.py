"""Lưu và nạp thế giới bằng SQLite (có sẵn trong Python, không cần cài)."""
import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS tiles   (x INTEGER, z INTEGER, data TEXT NOT NULL, PRIMARY KEY (x, z));
CREATE TABLE IF NOT EXISTS animals (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta    (k TEXT PRIMARY KEY, v TEXT NOT NULL);
"""


def open_db(path):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def save(con, world):
    with con:  # một transaction: lỗi giữa chừng thì không ghi gì cả
        con.execute("DELETE FROM tiles")
        con.executemany("INSERT INTO tiles VALUES (?, ?, ?)",
                        [(x, z, json.dumps(t)) for (x, z), t in world.tiles.items()])
        con.execute("DELETE FROM animals")
        con.executemany("INSERT INTO animals VALUES (?, ?)",
                        [(a["id"], json.dumps(a)) for a in world.animals.values()])
        con.execute("INSERT OR REPLACE INTO meta VALUES ('weather', ?)", (json.dumps(world.weather),))


def load(con, world):
    for x, z, data in con.execute("SELECT x, z, data FROM tiles"):
        world.tiles[(x, z)] = json.loads(data)
    for animal_id, data in con.execute("SELECT id, data FROM animals"):
        world.animals[animal_id] = json.loads(data)
    row = con.execute("SELECT v FROM meta WHERE k = 'weather'").fetchone()
    if row:
        world.weather.update(json.loads(row[0]))
