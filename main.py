"""程序入口：python main.py"""

import sys

from PySide6.QtWidgets import QApplication

from reader.db import connect
from reader.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    window = MainWindow(connect())
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
