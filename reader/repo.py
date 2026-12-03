"""数据访问层：书籍、章节、阅读进度的增删改查。

界面层只调用这里的函数，不直接写 SQL。
所有函数第一个参数都是 db.connect() 返回的连接。
"""

from datetime import datetime


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------- 书籍 ----------

def add_book(conn, title, file_path, author=""):
    """新增一本书，返回 book_id。"""
    cur = conn.execute(
        "INSERT INTO books (title, author, file_path, added_at) VALUES (?, ?, ?, ?)",
        (title, author, file_path, _now()),
    )
    conn.commit()
    return cur.lastrowid


def get_book(conn, book_id):
    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    return dict(row) if row else None


def list_books(conn):
    """书架列表：每本书附带章节总数和阅读进度（没有进度则为 None）。"""
    rows = conn.execute(
        """
        SELECT b.*,
               (SELECT COUNT(*) FROM chapters c WHERE c.book_id = b.id) AS chapter_count,
               p.chapter_seq AS progress_chapter_seq,
               p.scroll_pos  AS progress_scroll_pos
        FROM books b
        LEFT JOIN progress p ON p.book_id = b.id
        ORDER BY b.added_at DESC, b.id DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def delete_book(conn, book_id):
    conn.execute("DELETE FROM chapters WHERE book_id = ?", (book_id,))
    conn.execute("DELETE FROM progress WHERE book_id = ?", (book_id,))
    conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()


# ---------- 章节 ----------

def add_chapters(conn, book_id, chapters):
    """批量写入章节。chapters 是 [(标题, 正文), ...]，序号从 0 自动编排。"""
    conn.executemany(
        "INSERT INTO chapters (book_id, seq, title, content) VALUES (?, ?, ?, ?)",
        [(book_id, seq, title, content) for seq, (title, content) in enumerate(chapters)],
    )
    conn.commit()


def list_chapters(conn, book_id):
    """章节目录（不含正文），按序号排序。"""
    rows = conn.execute(
        "SELECT seq, title FROM chapters WHERE book_id = ? ORDER BY seq",
        (book_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_chapter(conn, book_id, seq):
    row = conn.execute(
        "SELECT * FROM chapters WHERE book_id = ? AND seq = ?",
        (book_id, seq),
    ).fetchone()
    return dict(row) if row else None


def chapter_count(conn, book_id):
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM chapters WHERE book_id = ?", (book_id,)
    ).fetchone()
    return row["n"]


# ---------- 阅读进度 ----------

def save_progress(conn, book_id, chapter_seq, scroll_pos=0):
    """保存/覆盖阅读进度（每本书只有一条）。"""
    conn.execute(
        """
        INSERT INTO progress (book_id, chapter_seq, scroll_pos, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(book_id) DO UPDATE SET
            chapter_seq = excluded.chapter_seq,
            scroll_pos  = excluded.scroll_pos,
            updated_at  = excluded.updated_at
        """,
        (book_id, chapter_seq, scroll_pos, _now()),
    )
    conn.commit()


def get_progress(conn, book_id):
    """读取进度，没读过返回 None。"""
    row = conn.execute(
        "SELECT * FROM progress WHERE book_id = ?", (book_id,)
    ).fetchone()
    return dict(row) if row else None
