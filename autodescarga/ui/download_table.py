from PySide6.QtWidgets import (
    QTableView, QHeaderView, QStyledItemDelegate, QStyleOptionProgressBar,
    QApplication, QStyle, QMenu,
)
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, Signal
from PySide6.QtGui import QColor, QPainter, QAction

from ..models import DownloadItem, DownloadStatus, DownloadProgress


COLUMNS = ["Filename", "Size", "Progress", "Speed", "ETA", "Status"]


def format_size(nbytes: int) -> str:
    if nbytes <= 0:
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if nbytes < 1024:
            return f"{nbytes:.1f} {unit}" if nbytes != int(nbytes) else f"{int(nbytes)} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} PB"


def format_speed(bps: float) -> str:
    if bps <= 0:
        return "—"
    return f"{format_size(bps)}/s"


def format_eta(seconds: float) -> str:
    if seconds <= 0:
        return "—"
    s = int(seconds)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m {s % 60}s"
    h = s // 3600
    m = (s % 3600) // 60
    return f"{h}h {m}m"


STATUS_COLORS = {
    DownloadStatus.QUEUED: "#a6adc8",
    DownloadStatus.DOWNLOADING: "#89b4fa",
    DownloadStatus.PAUSED: "#f9e2af",
    DownloadStatus.COMPLETED: "#a6e3a1",
    DownloadStatus.ERROR: "#f38ba8",
    DownloadStatus.CANCELLED: "#6c7086",
    DownloadStatus.MERGING: "#cba6f7",
}

PROGRESS_BAR_COLORS = {
    DownloadStatus.QUEUED: QColor("#45475a"),
    DownloadStatus.DOWNLOADING: QColor("#89b4fa"),
    DownloadStatus.PAUSED: QColor("#f9e2af"),
    DownloadStatus.COMPLETED: QColor("#a6e3a1"),
    DownloadStatus.ERROR: QColor("#f38ba8"),
    DownloadStatus.CANCELLED: QColor("#6c7086"),
    DownloadStatus.MERGING: QColor("#cba6f7"),
}


class DownloadTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: list[DownloadItem] = []
        self._id_to_row: dict[str, int] = {}

    def rowCount(self, parent=QModelIndex()):
        return len(self._items)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return COLUMNS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        item = self._items[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:  # Filename
                return item.filename or item.url[:60]
            elif col == 1:  # Size
                return format_size(item.total_size)
            elif col == 2:  # Progress
                return item.progress_percent
            elif col == 3:  # Speed
                return format_speed(item.speed_bps)
            elif col == 4:  # ETA
                return format_eta(item.eta_seconds)
            elif col == 5:  # Status
                return item.status.value

        if role == Qt.ForegroundRole and col == 5:
            color = STATUS_COLORS.get(item.status, "#cdd6f4")
            return QColor(color)

        if role == Qt.UserRole:
            return item

        return None

    def add_item(self, item: DownloadItem):
        row = len(self._items)
        self.beginInsertRows(QModelIndex(), row, row)
        self._items.append(item)
        self._id_to_row[item.id] = row
        self.endInsertRows()

    def remove_item(self, download_id: str):
        row = self._id_to_row.get(download_id)
        if row is None:
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        self._items.pop(row)
        self._rebuild_index()
        self.endRemoveRows()

    def update_progress(self, progress: DownloadProgress):
        row = self._id_to_row.get(progress.download_id)
        if row is None:
            return
        item = self._items[row]
        item.downloaded_bytes = progress.downloaded_bytes
        item.total_size = progress.total_size
        item.speed_bps = progress.speed_bps
        item.eta_seconds = progress.eta_seconds
        item.status = progress.status
        left = self.index(row, 0)
        right = self.index(row, len(COLUMNS) - 1)
        self.dataChanged.emit(left, right)

    def update_item_status(self, download_id: str, status: DownloadStatus):
        row = self._id_to_row.get(download_id)
        if row is None:
            return
        item = self._items[row]
        item.status = status
        if status == DownloadStatus.COMPLETED:
            item.speed_bps = 0
            item.eta_seconds = 0
        left = self.index(row, 0)
        right = self.index(row, len(COLUMNS) - 1)
        self.dataChanged.emit(left, right)

    def get_item(self, row: int) -> DownloadItem | None:
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def _rebuild_index(self):
        self._id_to_row = {item.id: i for i, item in enumerate(self._items)}


class ProgressBarDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index: QModelIndex):
        value = index.data(Qt.DisplayRole)
        if value is None:
            super().paint(painter, option, index)
            return

        item = index.data(Qt.UserRole)
        percent = float(value)

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)

        # Background
        bg_rect = option.rect.adjusted(4, 6, -4, -6)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#313244"))
        painter.drawRoundedRect(bg_rect, 4, 4)

        # Fill
        if percent > 0:
            fill_width = int(bg_rect.width() * percent / 100)
            fill_rect = bg_rect.adjusted(0, 0, -(bg_rect.width() - fill_width), 0)
            color = PROGRESS_BAR_COLORS.get(
                item.status if item else DownloadStatus.DOWNLOADING,
                QColor("#89b4fa")
            )
            painter.setBrush(color)
            painter.drawRoundedRect(fill_rect, 4, 4)

        # Text
        painter.setPen(QColor("#cdd6f4"))
        painter.drawText(option.rect, Qt.AlignCenter, f"{percent:.1f}%")
        painter.restore()


class DownloadTableView(QTableView):
    pause_requested = Signal(str)
    resume_requested = Signal(str)
    cancel_requested = Signal(str)
    remove_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableView.SelectRows)
        self.setSelectionMode(QTableView.SingleSelection)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        header = self.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.Interactive)

    def setup_columns(self):
        header = self.horizontalHeader()
        header.resizeSection(0, 280)  # Filename
        header.resizeSection(1, 90)   # Size
        header.resizeSection(2, 140)  # Progress
        header.resizeSection(3, 100)  # Speed
        header.resizeSection(4, 80)   # ETA
        # Status stretches

        self.setItemDelegateForColumn(2, ProgressBarDelegate(self))

    def _show_context_menu(self, pos):
        index = self.indexAt(pos)
        if not index.isValid():
            return

        item = index.data(Qt.UserRole)
        if not item:
            return

        menu = QMenu(self)

        if item.status == DownloadStatus.DOWNLOADING:
            pause_action = QAction("Pause", self)
            pause_action.triggered.connect(lambda: self.pause_requested.emit(item.id))
            menu.addAction(pause_action)
        elif item.status in (DownloadStatus.PAUSED, DownloadStatus.QUEUED):
            resume_action = QAction("Resume", self)
            resume_action.triggered.connect(lambda: self.resume_requested.emit(item.id))
            menu.addAction(resume_action)

        if item.status not in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED):
            cancel_action = QAction("Cancel", self)
            cancel_action.triggered.connect(lambda: self.cancel_requested.emit(item.id))
            menu.addAction(cancel_action)

        menu.addSeparator()
        remove_action = QAction("Remove", self)
        remove_action.triggered.connect(lambda: self.remove_requested.emit(item.id))
        menu.addAction(remove_action)

        menu.exec(self.viewport().mapToGlobal(pos))
