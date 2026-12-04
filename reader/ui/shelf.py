"""书架页：网格展示已导入书籍，含导入入口和阅读进度。"""

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

COVER_COLORS = [
    ("#e8f5e9", "#2e7d32"),
    ("#fff8e1", "#b07d10"),
    ("#e3f2fd", "#1565c0"),
    ("#fce4ec", "#c2185b"),
    ("#ede7f6", "#5e35b1"),
]


def make_cover(title, book_id, width=96, height=128):
    """生成纯文字封面占位图，颜色按 book_id 轮换。"""
    bg, fg = COVER_COLORS[book_id % len(COVER_COLORS)]
    pix = QPixmap(width, height)
    pix.fill(QColor(bg))
    painter = QPainter(pix)
    painter.setPen(QColor(fg))
    font = QFont("Microsoft YaHei", 11)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignCenter | Qt.TextWordWrap, title)
    painter.end()
    return pix


def progress_text(book):
    """根据章节进度算「读至 xx%」。"""
    total = book.get("chapter_count") or 0
    seq = book.get("progress_chapter_seq")
    if seq is None or total == 0:
        return "未开始"
    percent = min(100, round((seq + 1) / total * 100))
    return f"读至 {percent}%"


class ShelfPage(QWidget):
    """书架页。信号：open_book(book_id)、import_clicked()。"""

    open_book = Signal(int)
    import_clicked = Signal()
    night_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        toolbar = QHBoxLayout()
        title = QLabel("📚 我的书架")
        title.setObjectName("shelfTitle")
        night_btn = QPushButton("🌙")
        night_btn.setObjectName("fontBtn")
        night_btn.setToolTip("切换夜间模式")
        night_btn.clicked.connect(self.night_clicked)
        import_btn = QPushButton("＋ 导入书籍")
        import_btn.setObjectName("primaryBtn")
        import_btn.clicked.connect(self.import_clicked)
        toolbar.addWidget(title)
        toolbar.addStretch()
        toolbar.addWidget(night_btn)
        toolbar.addWidget(import_btn)

        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(QSize(96, 128))
        self.list.setGridSize(QSize(130, 190))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setSpacing(10)
        self.list.setWordWrap(True)
        self.list.itemClicked.connect(self._on_item_clicked)

        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.list)

    def refresh(self, books):
        """用 repo.list_books() 的结果刷新书架。"""
        self.list.clear()
        for book in books:
            item = QListWidgetItem()
            item.setIcon(QIcon(make_cover(book["title"], book["id"])))
            item.setText(f"{book['title']}\n{progress_text(book)}")
            item.setTextAlignment(Qt.AlignHCenter)
            item.setData(Qt.UserRole, book["id"])
            item.setSizeHint(QSize(120, 180))
            item.setToolTip(book["file_path"])
            self.list.addItem(item)

    def _on_item_clicked(self, item):
        self.open_book.emit(item.data(Qt.UserRole))
