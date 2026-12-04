"""阅读页：按章节显示正文，支持上一章/下一章、字号调节、进度保存。"""

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from reader import repo

FONT_SIZE_MIN = 9
FONT_SIZE_MAX = 28
FONT_SIZE_DEFAULT = 14


class ReaderPage(QWidget):
    """信号：back_clicked()（返回书架前主窗口会先保存进度）。"""

    night_clicked = Signal()

    def __init__(self, conn, on_back, parent=None):
        super().__init__(parent)
        self.conn = conn
        self._on_back = on_back
        self.book_id = None
        self.chapter_seq = 0
        self.total = 0
        self._restore_scroll = 0
        self.font_size = FONT_SIZE_DEFAULT

        # 顶部：返回 / 章节标题 / 字号
        back_btn = QPushButton("‹ 返回")
        back_btn.setObjectName("linkBtn")
        back_btn.clicked.connect(self._on_back)
        self.chapter_label = QLabel("")
        self.chapter_label.setObjectName("chapterTitle")
        font_down = QPushButton("A−")
        font_up = QPushButton("A＋")
        font_down.setObjectName("fontBtn")
        font_up.setObjectName("fontBtn")
        font_down.clicked.connect(lambda: self._change_font(-1))
        font_up.clicked.connect(lambda: self._change_font(1))
        night_btn = QPushButton("夜间")
        night_btn.setObjectName("fontBtn")
        night_btn.setToolTip("切换夜间模式")
        night_btn.clicked.connect(self.night_clicked)

        header = QHBoxLayout()
        header.addWidget(back_btn)
        header.addStretch()
        header.addWidget(self.chapter_label)
        header.addStretch()
        header.addWidget(font_down)
        header.addWidget(font_up)
        header.addWidget(night_btn)

        # 正文
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self._apply_font()

        # 底部：章节导航 + 进度
        prev_btn = QPushButton("‹ 上一章")
        next_btn = QPushButton("下一章 ›")
        prev_btn.setObjectName("linkBtn")
        next_btn.setObjectName("linkBtn")
        prev_btn.clicked.connect(lambda: self.go_chapter(self.chapter_seq - 1))
        next_btn.clicked.connect(lambda: self.go_chapter(self.chapter_seq + 1))
        self.progress_label = QLabel("")
        self.progress_label.setObjectName("hintLabel")

        footer = QHBoxLayout()
        footer.addWidget(prev_btn)
        footer.addStretch()
        footer.addWidget(self.progress_label)
        footer.addStretch()
        footer.addWidget(next_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.text)
        layout.addLayout(footer)

    # ---------- 对外接口 ----------

    def load_book(self, book_id):
        """打开一本书：从上次进度继续，没读过就从第 0 章开始。"""
        self.book_id = book_id
        self.total = repo.chapter_count(self.conn, book_id)
        progress = repo.get_progress(self.conn, book_id)
        if progress:
            self._restore_scroll = progress["scroll_pos"]
            self._show_chapter(min(progress["chapter_seq"], self.total - 1))
        else:
            self._restore_scroll = 0
            self._show_chapter(0)

    def save_progress(self):
        """把当前位置写进数据库（章节号 + 滚动条位置）。"""
        if self.book_id is None:
            return
        repo.save_progress(
            self.conn,
            self.book_id,
            self.chapter_seq,
            self.text.verticalScrollBar().value(),
        )

    def go_chapter(self, seq):
        """切换章节（自动先保存当前进度）。越界则忽略。"""
        if self.book_id is None or not (0 <= seq < self.total) or seq == self.chapter_seq:
            return
        self.save_progress()
        self._restore_scroll = 0
        self._show_chapter(seq)

    # ---------- 内部 ----------

    def _show_chapter(self, seq):
        chapter = repo.get_chapter(self.conn, self.book_id, seq)
        if chapter is None:
            return
        self.chapter_seq = seq
        self.chapter_label.setText(chapter["title"])
        self.text.setPlainText(chapter["content"])
        self.text.verticalScrollBar().setValue(self._restore_scroll)
        self._restore_scroll = 0
        percent = round((seq + 1) / self.total * 100) if self.total else 0
        self.progress_label.setText(f"第 {seq + 1} / {self.total} 章 · 全书 {percent}%")

    def _change_font(self, delta):
        self.font_size = max(FONT_SIZE_MIN, min(FONT_SIZE_MAX, self.font_size + delta))
        self._apply_font()

    def _apply_font(self):
        self.text.setFont(QFont("Microsoft YaHei", self.font_size))
