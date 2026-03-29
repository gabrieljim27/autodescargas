from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QSpinBox, QFileDialog,
    QLineEdit,
)
from PySide6.QtCore import Qt

from ..models import DownloadItem
from ..config import AppConfig


class AddUrlDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._items: list[DownloadItem] = []
        self._dest_folder = config.default_download_folder
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("Add Downloads")
        self.setMinimumSize(550, 420)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Add URLs")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        # URL text area
        hint = QLabel("Paste one URL per line:")
        layout.addWidget(hint)

        self.url_edit = QPlainTextEdit()
        self.url_edit.setPlaceholderText(
            "https://example.com/file1.zip\n"
            "https://example.com/file2.iso\n"
            "https://example.com/file3.tar.gz"
        )
        layout.addWidget(self.url_edit, 1)

        # Options row
        opts_layout = QHBoxLayout()

        # Segments
        opts_layout.addWidget(QLabel("Segments:"))
        self.segments_spin = QSpinBox()
        self.segments_spin.setRange(1, 16)
        self.segments_spin.setValue(self.config.default_segments)
        opts_layout.addWidget(self.segments_spin)

        opts_layout.addSpacing(20)

        # Destination folder
        opts_layout.addWidget(QLabel("Folder:"))
        self.folder_edit = QLineEdit(self._dest_folder)
        self.folder_edit.setReadOnly(True)
        opts_layout.addWidget(self.folder_edit, 1)

        browse_btn = QPushButton("Browse")
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._browse_folder)
        opts_layout.addWidget(browse_btn)

        layout.addLayout(opts_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        add_btn = QPushButton("Add Downloads")
        add_btn.clicked.connect(self._on_add)
        btn_layout.addWidget(add_btn)

        layout.addLayout(btn_layout)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Download Folder", self._dest_folder)
        if folder:
            self._dest_folder = folder
            self.folder_edit.setText(folder)

    def _on_add(self):
        text = self.url_edit.toPlainText().strip()
        if not text:
            return

        urls = [line.strip() for line in text.splitlines() if line.strip()]
        segments = self.segments_spin.value()

        self._items = []
        for url in urls:
            if not (url.startswith("http://") or url.startswith("https://") or url.startswith("ftp://")):
                continue
            item = DownloadItem(
                url=url,
                destination_folder=self._dest_folder,
                num_segments=segments,
            )
            self._items.append(item)

        if self._items:
            self.accept()

    def get_items(self) -> list[DownloadItem]:
        return self._items
