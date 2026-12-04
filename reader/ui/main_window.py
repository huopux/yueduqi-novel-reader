"""主窗口：书架页与阅读页的切换（QStackedWidget），导入书籍，关闭时保存进度。"""

import os

from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QStackedWidget

from reader import parser, repo
from reader.ui.reader_view import ReaderPage
from reader.ui.shelf import ShelfPage

STYLESHEET = """
QMainWindow, QWidget { background: #f2f3f7; color: #33344a; font-family: "Microsoft YaHei"; }
#shelfTitle { font-size: 18px; font-weight: bold; color: #2a2b3d; }
#primaryBtn {
    background: #4a6cf7; color: white; border: none; border-radius: 6px;
    padding: 8px 16px; font-size: 13px; font-weight: bold;
}
#primaryBtn:hover { background: #3b5ce0; }
#linkBtn { color: #4a6cf7; border: none; font-size: 13px; padding: 6px 10px; }
#linkBtn:hover { text-decoration: underline; }
#fontBtn {
    border: 1px solid #c5c7d8; border-radius: 4px; background: #fafbfd;
    padding: 4px 10px; color: #55566e;
}
#chapterTitle { font-size: 14px; font-weight: bold; color: #2a2b3d; }
#hintLabel { color: #8a8ba0; font-size: 12px; }
QListWidget { background: white; border: 1px solid #e0e1ec; border-radius: 8px; }
QPlainTextEdit {
    background: #fffdf8; border: 1px solid #e0e1ec; border-radius: 8px;
    padding: 12px; line-height: 1.8;
}
"""

NIGHT_STYLESHEET = """
QMainWindow, QWidget { background: #15151f; color: #d5d5e5; font-family: "Microsoft YaHei"; }
#shelfTitle { font-size: 18px; font-weight: bold; color: #ececf4; }
#primaryBtn {
    background: #7c92ff; color: #15151f; border: none; border-radius: 6px;
    padding: 8px 16px; font-size: 13px; font-weight: bold;
}
#primaryBtn:hover { background: #96abff; }
#linkBtn { color: #7c92ff; border: none; font-size: 13px; padding: 6px 10px; }
#linkBtn:hover { text-decoration: underline; }
#fontBtn {
    border: 1px solid #363648; border-radius: 4px; background: #2b2b3d;
    padding: 4px 10px; color: #b0b0c5;
}
#chapterTitle { font-size: 14px; font-weight: bold; color: #ececf4; }
#hintLabel { color: #8a8aa0; font-size: 12px; }
QListWidget { background: #22222f; border: 1px solid #363648; border-radius: 8px; }
QPlainTextEdit {
    background: #1d1d2a; border: 1px solid #363648; border-radius: 8px;
    padding: 12px; line-height: 1.8; color: #d5d5e5;
}
"""


class MainWindow(QMainWindow):
    def __init__(self, conn, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("建伟小说阅读器")
        self.resize(860, 620)
        self.setStyleSheet(STYLESHEET)

        self.stack = QStackedWidget()
        self.shelf = ShelfPage()
        self.reader = ReaderPage(conn, on_back=self.show_shelf)
        self.stack.addWidget(self.shelf)
        self.stack.addWidget(self.reader)
        self.setCentralWidget(self.stack)

        self.shelf.import_clicked.connect(self.import_book)
        self.shelf.open_book.connect(self.open_book)
        self.shelf.night_clicked.connect(self.toggle_theme)
        self.reader.night_clicked.connect(self.toggle_theme)

        self.night_mode = False
        self.refresh_shelf()

    def toggle_theme(self):
        self.night_mode = not self.night_mode
        self.setStyleSheet(NIGHT_STYLESHEET if self.night_mode else STYLESHEET)

    # ---------- 页面切换 ----------

    def show_shelf(self):
        self.reader.save_progress()
        self.refresh_shelf()
        self.stack.setCurrentWidget(self.shelf)

    def open_book(self, book_id):
        self.reader.load_book(book_id)
        book = repo.get_book(self.conn, book_id)
        self.setWindowTitle(f"建伟小说阅读器 — {book['title']}")
        self.stack.setCurrentWidget(self.reader)

    # ---------- 书架操作 ----------

    def refresh_shelf(self):
        self.setWindowTitle("建伟小说阅读器")
        self.shelf.refresh(repo.list_books(self.conn))

    def import_book(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "导入书籍", "", "电子书 (*.txt *.epub)"
        )
        if not paths:
            return
        imported, failed = 0, []
        for path in paths:
            try:
                title, chapters = parser.parse_file(path)
                book_id = repo.add_book(self.conn, title, path)
                repo.add_chapters(self.conn, book_id, chapters)
                imported += 1
            except Exception as e:  # 单个文件失败不拖垮整批导入
                failed.append(f"{os.path.basename(path)}：{e}")
        self.refresh_shelf()
        msg = f"成功导入 {imported} 本书。"
        if failed:
            msg += "\n\n以下文件失败：\n" + "\n".join(failed)
        QMessageBox.information(self, "导入完成", msg)

    # ---------- 退出 ----------

    def closeEvent(self, event):
        if self.conn is not None:
            self.reader.save_progress()
            self.conn.close()
            self.conn = None
        super().closeEvent(event)
