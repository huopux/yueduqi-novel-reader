"""Web 版后端：FastAPI 应用。

数据层（repo）和解析层（parser）与桌面版完全共用——这正是三层架构的回报：
换「前台」不用动「管理员」和「书库」。
"""

import os
import threading

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from reader import parser, repo
from reader.db import connect

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


def fix_filename(name):
    """multipart 文件名按 latin-1 解出的 UTF-8 乱码还原（浏览器上传常见）。"""
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


class ProgressIn(BaseModel):
    chapter_seq: int
    scroll_pos: int = 0


def create_app(db_path=None):
    """应用工厂：测试传临时数据库路径，运行时用默认路径。"""
    app = FastAPI(title="建伟小说阅读器 Web 版")
    conn = connect(db_path, check_same_thread=False)
    lock = threading.Lock()  # sqlite 连接串行化，接口在多线程下也安全

    def book_or_404(book_id):
        book = repo.get_book(conn, book_id)
        if book is None:
            raise HTTPException(status_code=404, detail="书不存在")
        return book

    @app.get("/api/books")
    def list_books():
        with lock:
            books = repo.list_books(conn)
        for b in books:
            total = b["chapter_count"]
            seq = b["progress_chapter_seq"]
            b["percent"] = (
                0 if (seq is None or not total)
                else min(100, round((seq + 1) / total * 100))
            )
        return books

    @app.post("/api/books", status_code=201)
    async def import_book(file: UploadFile):
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="文件为空")
        text = parser.decode_bytes(raw)
        filename = fix_filename(file.filename or "未命名.txt")
        title = os.path.splitext(os.path.basename(filename))[0]
        chapters = parser.split_chapters(text)
        with lock:
            book_id = repo.add_book(conn, title, filename)
            repo.add_chapters(conn, book_id, chapters)
        return {"id": book_id, "title": title, "chapter_count": len(chapters)}

    @app.delete("/api/books/{book_id}")
    def delete_book(book_id: int):
        with lock:
            book_or_404(book_id)
            repo.delete_book(conn, book_id)
        return {"ok": True}

    @app.get("/api/books/{book_id}/chapters")
    def list_chapters(book_id: int):
        with lock:
            book_or_404(book_id)
            return repo.list_chapters(conn, book_id)

    @app.get("/api/books/{book_id}/chapters/{seq}")
    def get_chapter(book_id: int, seq: int):
        with lock:
            chapter = repo.get_chapter(conn, book_id, seq)
        if chapter is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        return chapter

    @app.get("/api/books/{book_id}/progress")
    def get_progress(book_id: int):
        with lock:
            book_or_404(book_id)
            progress = repo.get_progress(conn, book_id)
        if progress is None:
            raise HTTPException(status_code=404, detail="还没有阅读进度")
        return progress

    @app.put("/api/books/{book_id}/progress")
    def save_progress(book_id: int, body: ProgressIn):
        with lock:
            book_or_404(book_id)
            repo.save_progress(conn, book_id, body.chapter_seq, body.scroll_pos)
        return {"ok": True}

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    return app
