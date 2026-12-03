"""数据库连接与建表。

数据库文件默认放用户目录 AppData\\Local\\建伟小说阅读器\\reader.db，
测试时传入临时路径即可，与真实数据隔离。
"""

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    author     TEXT DEFAULT '',
    file_path  TEXT NOT NULL,
    added_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapters (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id    INTEGER NOT NULL REFERENCES books(id),
    seq        INTEGER NOT NULL,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS progress (
    book_id      INTEGER PRIMARY KEY REFERENCES books(id),
    chapter_seq  INTEGER NOT NULL DEFAULT 0,
    scroll_pos   INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL
);
"""

APP_DIR_NAME = "建伟小说阅读器"
DB_NAME = "reader.db"


def default_db_path():
    """真实运行时的数据库路径：%LOCALAPPDATA%\\建伟小说阅读器\\reader.db"""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_DIR_NAME, DB_NAME)


def connect(db_path=None, check_same_thread=True):
    """打开（必要时创建）数据库并确保表结构存在。

    check_same_thread=False 供 Web 服务使用（FastAPI 在线程池里跑接口）。
    """
    if db_path is None:
        db_path = default_db_path()
    if db_path != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()
