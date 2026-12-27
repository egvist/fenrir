from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QComboBox,
    QHBoxLayout,
    QPushButton,
)

from PySide6.QtCore import Signal, Slot, Qt, QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkRequest,
    QNetworkReply,
)

from mediaatlas.domain.models import LibraryEntry
from mediaatlas.domain.enums import LibraryStatus

class LibraryEntryWidget(QWidget):

    status_changed = Signal(object, object)
    rating_changed = Signal(object, object)
    remove_requested = Signal(object)
    open_detail_requested = Signal(object)
    
    def __init__(self, entry: LibraryEntry):
        super().__init__()
        self.entry = entry
        self.setup_ui()
        

    def setup_ui(self):
        main_layout = QHBoxLayout(self)

        self.cover_label = QLabel("No Cover")
        self.cover_label.setFixedSize(72, 96)
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.status_combo = QComboBox()

        display_title = self.entry.title or f"Game ID: {self.entry.media_key[2]}"
        self.id_label = QLabel(display_title)

        self.status_label = QLabel("Status:")
        self.status_combo.addItem("Planned", LibraryStatus.PLANNED)
        self.status_combo.addItem("In Progress", LibraryStatus.IN_PROGRESS)
        self.status_combo.addItem("Completed", LibraryStatus.COMPLETED)

        self.rating_label = QLabel("My Rating")
        self.rating_combo = QComboBox()
        self.rating_combo.addItem("Not Rated", None)
        for rating in range(1, 11):
            self.rating_combo.addItem(f"{rating}/10", rating)

        index_rating = self.rating_combo.findData(self.entry.rating)
        if index_rating != -1:
            self.rating_combo.setCurrentIndex(index_rating)

        index_status = self.status_combo.findData(self.entry.status)
        if index_status != -1:
            self.status_combo.setCurrentIndex(index_status)

        self.remove_button = QPushButton("Remove")
        self.view_details_button = QPushButton("View Details")

        main_layout.addWidget(self.cover_label)
        main_layout.addWidget(self.id_label)
        main_layout.addStretch()
        main_layout.addWidget(self.status_label)
        main_layout.addWidget(self.status_combo)
        main_layout.addWidget(self.rating_label)
        main_layout.addWidget(self.rating_combo)
        main_layout.addWidget(self.view_details_button)
        main_layout.addWidget(self.remove_button)
        
        is_completed = (self.entry.status == LibraryStatus.COMPLETED)

        self.rating_label.setVisible(is_completed)
        self.rating_combo.setVisible(is_completed)
            
        self.status_combo.currentIndexChanged.connect(self.handle_status_changed)
        self.rating_combo.currentIndexChanged.connect(self.handle_rating_changed)
        self.remove_button.clicked.connect(self.handle_remove_clicked)
        self.view_details_button.clicked.connect(self.handle_view_details_clicked)

        self.load_cover()

    @Slot()
    def handle_view_details_clicked(self):
        self.open_detail_requested.emit(self.entry.media_key)

    @Slot()
    def handle_remove_clicked(self):
        self.remove_requested.emit(self.entry.media_key)

    def load_cover(self):
        url = self.entry.cover_url

        if not url:
            return
        if url.startswith("//"):
            url = "https:" + url

        self.manager = QNetworkAccessManager(self)
        self.manager.finished.connect(self.handle_cover_loaded)

        request = QNetworkRequest(QUrl(url))
        self.manager.get(request)


    @Slot(int)
    def handle_status_changed(self, index: int):
        if index == -1:
            return
        
        
        new_status = LibraryStatus(self.status_combo.itemData(index))

        if new_status == self.entry.status:
            return

        self.status_changed.emit(self.entry.media_key, new_status)

    @Slot(int)
    def handle_rating_changed(self, index: int):
        if index == -1:
            return
        new_rating = self.rating_combo.itemData(index)
        if new_rating is not None:
            if not isinstance(new_rating, int):
                return
        if new_rating == self.entry.rating:
            return
        self.rating_changed.emit(self.entry.media_key, new_rating)

    @Slot(object)
    def handle_cover_loaded(self, reply):

        if reply.error() != QNetworkReply.NetworkError.NoError:
            reply.deleteLater()
            return

        pixmap = QPixmap()
        loaded = pixmap.loadFromData(reply.readAll())

        if loaded:
            scaled_pixmap = pixmap.scaled(72,96,Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.cover_label.setPixmap(scaled_pixmap)

        reply.deleteLater()
