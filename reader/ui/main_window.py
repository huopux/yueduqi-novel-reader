"""主窗口：书架页与阅读页的切换（QStackedWidget），导入书籍，关闭时保存进度。"""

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

        self.refresh_shelf()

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
            self, "导入书籍", "", "文本文件 (*.txt)"
        )
        if not paths:
            return
        for path in paths:
            title, chapters = parser.parse_txt(path)
            book_id = repo.add_book(self.conn, title, path)
            repo.add_chapters(self.conn, book_id, chapters)
        self.refresh_shelf()
        QMessageBox.information(self, "导入完成", f"成功导入 {len(paths)} 本书。")

    # ---------- 退出 ----------

    def closeEvent(self, event):
        if self.conn is not None:
            self.reader.save_progress()
            self.conn.close()
            self.conn = None
        super().closeEvent(event)
