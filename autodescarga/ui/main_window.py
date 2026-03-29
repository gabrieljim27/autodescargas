import os
import subprocess
import sys

from PySide6.QtWidgets import (
    QMainWindow, QToolBar, QWidget, QVBoxLayout,
    QStatusBar, QLabel, QSpinBox, QHBoxLayout, QFileDialog,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QIcon

from ..config import AppConfig
from ..engine import DownloadEngine
from ..queue_manager import QueueManager
from ..models import DownloadStatus, DownloadProgress
from .download_table import DownloadTableView, DownloadTableModel
from .add_dialog import AddUrlDialog


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = AppConfig.load()
        self.engine = DownloadEngine()
        self.queue_manager = QueueManager(self.engine, self.config)

        self._setup_ui()
        self._connect_signals()
        self.engine.start()

    def _setup_ui(self):
        self.setWindowTitle("AutoDescarga - Download Manager")
        self.setMinimumSize(900, 550)
        self.resize(1050, 650)

        # --- Toolbar ---
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        toolbar.setIconSize(toolbar.iconSize())
        self.addToolBar(toolbar)

        self.add_action = QAction("+ Add URLs", self)
        self.add_action.setToolTip("Add download URLs")
        toolbar.addAction(self.add_action)

        toolbar.addSeparator()

        self.pause_all_action = QAction("Pause All", self)
        toolbar.addAction(self.pause_all_action)

        self.resume_all_action = QAction("Resume All", self)
        toolbar.addAction(self.resume_all_action)

        toolbar.addSeparator()

        self.clear_completed_action = QAction("Clear Completed", self)
        toolbar.addAction(self.clear_completed_action)

        # Spacer
        spacer = QWidget()
        spacer.setFixedWidth(20)
        toolbar.addWidget(spacer)

        # Concurrent downloads spinner
        conc_label = QLabel("  Simultaneous: ")
        toolbar.addWidget(conc_label)

        self.conc_spin = QSpinBox()
        self.conc_spin.setRange(1, 8)
        self.conc_spin.setValue(self.config.max_concurrent)
        self.conc_spin.setFixedWidth(60)
        toolbar.addWidget(self.conc_spin)

        # --- Central widget: table ---
        self.table_model = DownloadTableModel()
        self.table_view = DownloadTableView()
        self.table_view.setModel(self.table_model)
        self.table_view.setup_columns()

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table_view)
        self.setCentralWidget(central)

        # --- Status bar ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.active_label = QLabel("Active: 0")
        self.speed_label = QLabel("Speed: —")
        self.folder_label = QLabel(f"Folder: {self.config.default_download_folder}")

        self.status_bar.addWidget(self.active_label)
        self.status_bar.addWidget(self.speed_label)
        self.status_bar.addPermanentWidget(self.folder_label)

        # Status update timer
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._update_status_bar)
        self._status_timer.start(1000)

    def _connect_signals(self):
        self.add_action.triggered.connect(self._on_add_urls)
        self.pause_all_action.triggered.connect(self._on_pause_all)
        self.resume_all_action.triggered.connect(self._on_resume_all)
        self.clear_completed_action.triggered.connect(self._on_clear_completed)
        self.conc_spin.valueChanged.connect(self._on_concurrency_changed)

        self.engine.progress_updated.connect(self._on_progress)
        self.engine.download_finished.connect(self._on_finished)

        self.table_view.pause_requested.connect(self.queue_manager.pause_download)
        self.table_view.resume_requested.connect(self.queue_manager.resume_download)
        self.table_view.cancel_requested.connect(self._on_cancel_download)
        self.table_view.remove_requested.connect(self._on_remove_download)

    def _on_add_urls(self):
        dialog = AddUrlDialog(self.config, self)
        if dialog.exec():
            items = dialog.get_items()
            for item in items:
                self.table_model.add_item(item)
                self.queue_manager.add_download(item)

    def _on_pause_all(self):
        self.queue_manager.pause_all()
        for item in self.queue_manager.all_items.values():
            if item.status == DownloadStatus.PAUSED:
                self.table_model.update_item_status(item.id, DownloadStatus.PAUSED)

    def _on_resume_all(self):
        self.queue_manager.resume_all()
        for item in self.queue_manager.all_items.values():
            if item.status == DownloadStatus.DOWNLOADING:
                self.table_model.update_item_status(item.id, DownloadStatus.DOWNLOADING)

    def _on_clear_completed(self):
        completed = [
            item.id for item in self.queue_manager.all_items.values()
            if item.status in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED, DownloadStatus.ERROR)
        ]
        for did in completed:
            self.table_model.remove_item(did)
            self.queue_manager.remove_download(did)

    def _on_cancel_download(self, download_id: str):
        self.queue_manager.cancel_download(download_id)
        self.table_model.update_item_status(download_id, DownloadStatus.CANCELLED)

    def _on_remove_download(self, download_id: str):
        self.queue_manager.remove_download(download_id)
        self.table_model.remove_item(download_id)

    def _on_concurrency_changed(self, value: int):
        self.queue_manager.set_max_concurrent(value)
        self.config.max_concurrent = value

    def _on_progress(self, progress: DownloadProgress):
        self.table_model.update_progress(progress)
        # Also update filename if resolved
        item = self.queue_manager.all_items.get(progress.download_id)
        if item and item.filename:
            row = self.table_model._id_to_row.get(progress.download_id)
            if row is not None:
                model_item = self.table_model._items[row]
                if model_item.filename != item.filename:
                    model_item.filename = item.filename

    def _on_finished(self, download_id: str, status: DownloadStatus):
        self.table_model.update_item_status(download_id, status)

    def _update_status_bar(self):
        active = sum(
            1 for item in self.queue_manager.all_items.values()
            if item.status == DownloadStatus.DOWNLOADING
        )
        total_speed = sum(
            item.speed_bps for item in self.queue_manager.all_items.values()
            if item.status == DownloadStatus.DOWNLOADING
        )
        from .download_table import format_speed
        self.active_label.setText(f"  Active: {active}  ")
        self.speed_label.setText(f"  Speed: {format_speed(total_speed)}  ")

    def closeEvent(self, event):
        self.engine.stop()
        self.config.save()
        super().closeEvent(event)
