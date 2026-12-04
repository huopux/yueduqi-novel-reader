"""界面冒烟测试：离屏（offscreen）模式下验证「导入 → 打开 → 翻章 → 进度记忆」主链路。

不依赖显示器，QT_QPA_PLATFORM=offscreen 下运行。
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from reader import repo
from reader.db import connect
from reader.ui.main_window import MainWindow


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def window(app, tmp_path):
    conn = connect(str(tmp_path / "test.db"))
    win = MainWindow(conn)
    yield win
    win.close()


def _import_book(win, tmp_path, content="第一章 起\n内容一\n第二章 承\n内容二\n第三章 转\n内容三"):
    from reader import parser

    p = tmp_path / "冒烟测试.txt"
    p.write_bytes(content.encode("utf-8"))
    title, chapters = parser.parse_txt(str(p))
    bid = repo.add_book(win.conn, title, str(p))
    repo.add_chapters(win.conn, bid, chapters)
    win.refresh_shelf()
    return bid


class TestShelf:
    def test_import_shows_book(self, window, tmp_path):
        _import_book(window, tmp_path)
        assert window.shelf.list.count() == 1
        item = window.shelf.list.item(0)
        assert "冒烟测试" in item.text()
        assert "未开始" in item.text()


class TestReader:
    def test_open_book_shows_first_chapter(self, window, tmp_path):
        bid = _import_book(window, tmp_path)
        window.open_book(bid)
        assert window.stack.currentWidget() is window.reader
        assert window.reader.chapter_label.text() == "第一章 起"
        assert "内容一" in window.reader.text.toPlainText()

    def test_chapter_navigation(self, window, tmp_path):
        bid = _import_book(window, tmp_path)
        window.open_book(bid)
        window.reader.go_chapter(1)
        assert window.reader.chapter_label.text() == "第二章 承"
        window.reader.go_chapter(99)  # 越界应忽略
        assert window.reader.chapter_seq == 1

    def test_progress_persists_across_reopen(self, window, tmp_path):
        bid = _import_book(window, tmp_path)
        window.open_book(bid)
        window.reader.go_chapter(2)
        window.reader.save_progress()
        window.show_shelf()
        window.open_book(bid)  # 重新打开应回到第三章
        assert window.reader.chapter_seq == 2
        assert window.reader.chapter_label.text() == "第三章 转"

    def test_shelf_shows_progress_percent(self, window, tmp_path):
        bid = _import_book(window, tmp_path)
        window.open_book(bid)
        window.reader.go_chapter(2)  # 3 章中的第 3 章 → 100%
        window.show_shelf()
        item = window.shelf.list.item(0)
        assert "100%" in item.text()

    def test_close_saves_progress(self, window, tmp_path):
        bid = _import_book(window, tmp_path)
        window.open_book(bid)
        window.reader.go_chapter(1)
        window.close()  # 关闭窗口后连接随之关闭，用新连接验证进度已落盘
        conn2 = connect(str(tmp_path / "test.db"))
        assert repo.get_progress(conn2, bid)["chapter_seq"] == 1
        conn2.close()

    def test_toggle_theme(self, window):
        from reader.ui.main_window import NIGHT_STYLESHEET, STYLESHEET

        assert window.night_mode is False
        window.toggle_theme()
        assert window.night_mode is True
        assert window.styleSheet() == NIGHT_STYLESHEET
        window.toggle_theme()
        assert window.styleSheet() == STYLESHEET
