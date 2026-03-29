def get_stylesheet() -> str:
    return """
    QMainWindow {
        background-color: #1e1e2e;
    }

    QWidget {
        color: #cdd6f4;
        font-family: "Segoe UI", sans-serif;
        font-size: 13px;
    }

    /* Toolbar */
    QToolBar {
        background-color: #181825;
        border: none;
        padding: 6px;
        spacing: 6px;
    }

    QToolBar QToolButton {
        background-color: #313244;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 8px 16px;
        font-weight: bold;
        min-width: 80px;
    }

    QToolBar QToolButton:hover {
        background-color: #45475a;
        border-color: #89b4fa;
    }

    QToolBar QToolButton:pressed {
        background-color: #585b70;
    }

    /* Table */
    QTableView {
        background-color: #1e1e2e;
        alternate-background-color: #181825;
        border: none;
        gridline-color: #313244;
        selection-background-color: #313244;
        selection-color: #cdd6f4;
    }

    QTableView::item {
        padding: 6px;
        border-bottom: 1px solid #313244;
    }

    QHeaderView::section {
        background-color: #181825;
        color: #a6adc8;
        border: none;
        border-bottom: 2px solid #89b4fa;
        padding: 8px 12px;
        font-weight: bold;
        font-size: 12px;
        text-transform: uppercase;
    }

    /* Scrollbar */
    QScrollBar:vertical {
        background-color: #1e1e2e;
        width: 10px;
        margin: 0;
    }

    QScrollBar::handle:vertical {
        background-color: #45475a;
        border-radius: 5px;
        min-height: 30px;
    }

    QScrollBar::handle:vertical:hover {
        background-color: #585b70;
    }

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0;
    }

    QScrollBar:horizontal {
        background-color: #1e1e2e;
        height: 10px;
    }

    QScrollBar::handle:horizontal {
        background-color: #45475a;
        border-radius: 5px;
        min-width: 30px;
    }

    /* Status bar */
    QStatusBar {
        background-color: #181825;
        color: #a6adc8;
        border-top: 1px solid #313244;
        padding: 4px;
    }

    /* Dialogs */
    QDialog {
        background-color: #1e1e2e;
    }

    QPlainTextEdit {
        background-color: #181825;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 8px;
        font-family: "Cascadia Code", "Consolas", monospace;
        font-size: 12px;
    }

    QPlainTextEdit:focus {
        border-color: #89b4fa;
    }

    QLineEdit {
        background-color: #181825;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 8px;
    }

    QLineEdit:focus {
        border-color: #89b4fa;
    }

    QPushButton {
        background-color: #89b4fa;
        color: #1e1e2e;
        border: none;
        border-radius: 6px;
        padding: 8px 20px;
        font-weight: bold;
    }

    QPushButton:hover {
        background-color: #b4d0fb;
    }

    QPushButton:pressed {
        background-color: #74c7ec;
    }

    QPushButton#cancelBtn {
        background-color: #45475a;
        color: #cdd6f4;
    }

    QPushButton#cancelBtn:hover {
        background-color: #585b70;
    }

    QSpinBox {
        background-color: #181825;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 6px;
    }

    QSpinBox:focus {
        border-color: #89b4fa;
    }

    QLabel {
        color: #a6adc8;
    }

    QLabel#titleLabel {
        color: #cdd6f4;
        font-size: 14px;
        font-weight: bold;
    }

    /* Context menu */
    QMenu {
        background-color: #313244;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 4px;
    }

    QMenu::item {
        padding: 8px 24px;
        border-radius: 4px;
    }

    QMenu::item:selected {
        background-color: #45475a;
    }

    /* Combo box */
    QComboBox {
        background-color: #181825;
        color: #cdd6f4;
        border: 1px solid #45475a;
        border-radius: 6px;
        padding: 6px 12px;
    }

    QComboBox:hover {
        border-color: #89b4fa;
    }

    QComboBox::drop-down {
        border: none;
        width: 24px;
    }

    QComboBox QAbstractItemView {
        background-color: #313244;
        color: #cdd6f4;
        border: 1px solid #45475a;
        selection-background-color: #45475a;
    }
    """
