"""repo 层测试：书籍、章节、进度的读写。全部使用内存数据库，不碰真实数据。"""

import pytest

from reader import repo
from reader.db import connect, default_db_path


@pytest.fixture()
def conn():
    c = connect(":memory:")
    yield c
    c.close()


@pytest.fixture()
def book_id(conn):
    bid = repo.add_book(conn, "测试小说", "/tmp/测试小说.txt", author="作者甲")
    repo.add_chapters(conn, bid, [("第一章 开始", "内容一"), ("第二章 继续", "内容二")])
    return bid


class TestBooks:
    def test_add_and_get(self, conn):
        bid = repo.add_book(conn, "雪中悍刀行", "/books/xue.txt", author="烽火戏诸侯")
        book = repo.get_book(conn, bid)
        assert book["title"] == "雪中悍刀行"
        assert book["author"] == "烽火戏诸侯"
        assert book["added_at"]

    def test_author_defaults_empty(self, conn):
        bid = repo.add_book(conn, "无作者", "/x.txt")
        assert repo.get_book(conn, bid)["author"] == ""

    def test_list_books_with_progress(self, conn, book_id):
        repo.save_progress(conn, book_id, chapter_seq=1, scroll_pos=120)
        books = repo.list_books(conn)
        assert len(books) == 1
        assert books[0]["chapter_count"] == 2
        assert books[0]["progress_chapter_seq"] == 1
        assert books[0]["progress_scroll_pos"] == 120

    def test_list_books_without_progress(self, conn, book_id):
        books = repo.list_books(conn)
        assert books[0]["progress_chapter_seq"] is None

    def test_delete_book_cascades(self, conn, book_id):
        repo.save_progress(conn, book_id, 0)
        repo.delete_book(conn, book_id)
        assert repo.get_book(conn, book_id) is None
        assert repo.chapter_count(conn, book_id) == 0
        assert repo.get_progress(conn, book_id) is None


class TestChapters:
    def test_seq_auto_assigned(self, conn, book_id):
        toc = repo.list_chapters(conn, book_id)
        assert [c["seq"] for c in toc] == [0, 1]
        assert toc[0]["title"] == "第一章 开始"

    def test_get_chapter_content(self, conn, book_id):
        ch = repo.get_chapter(conn, book_id, 1)
        assert ch["content"] == "内容二"

    def test_get_missing_chapter(self, conn, book_id):
        assert repo.get_chapter(conn, book_id, 99) is None

    def test_chapter_count(self, conn, book_id):
        assert repo.chapter_count(conn, book_id) == 2


class TestProgress:
    def test_no_progress_returns_none(self, conn, book_id):
        assert repo.get_progress(conn, book_id) is None

    def test_save_and_read(self, conn, book_id):
        repo.save_progress(conn, book_id, 1, 50)
        p = repo.get_progress(conn, book_id)
        assert p["chapter_seq"] == 1
        assert p["scroll_pos"] == 50

    def test_save_overwrites(self, conn, book_id):
        repo.save_progress(conn, book_id, 0, 0)
        repo.save_progress(conn, book_id, 1, 88)
        p = repo.get_progress(conn, book_id)
        assert p["chapter_seq"] == 1
        assert p["scroll_pos"] == 88


class TestDbPathMigration:
    def test_old_dir_db_migrated(self, tmp_path, monkeypatch):
        """改名前的旧数据目录（建伟小说阅读器）应自动搬到新目录（阅读器）。"""
        import os

        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
        old_db = tmp_path / "建伟小说阅读器" / "reader.db"
        old_db.parent.mkdir(parents=True)
        old_db.write_bytes(b"fake-db")

        path = default_db_path()
        assert path == str(tmp_path / "阅读器" / "reader.db")
        assert os.path.exists(path)
        assert not old_db.exists()

    def test_new_dir_wins_when_both_exist(self, tmp_path, monkeypatch):
        """新旧目录都有库时，不动旧文件，直接用新目录。"""
        import os

        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
        old_db = tmp_path / "建伟小说阅读器" / "reader.db"
        old_db.parent.mkdir(parents=True)
        old_db.write_bytes(b"old")
        new_db = tmp_path / "阅读器" / "reader.db"
        new_db.parent.mkdir(parents=True)
        new_db.write_bytes(b"new")

        path = default_db_path()
        assert path == str(new_db)
        assert old_db.exists()  # 旧文件保留不动
        assert open(path, "rb").read() == b"new"
