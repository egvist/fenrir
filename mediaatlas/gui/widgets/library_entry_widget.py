from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QComboBox,
    QHBoxLayout,
)

from mediaatlas.domain.models import LibraryEntry
from mediaatlas.domain.enums import LibraryStatus
from PySide6.QtCore import Signal, Slot

class LibraryEntryWidget(QWidget):

    status_changed = Signal(object, object)
    rating_changed = Signal(object, object)
    
    def __init__(self, entry: LibraryEntry):
        super().__init__()
        self.entry = entry
        self.setup_ui()
        

    def setup_ui(self):
        main_layout = QHBoxLayout(self)
        self.status_combo = QComboBox()
        self.id_label = QLabel(f"Game ID: {self.entry.media_key[2]}")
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

        main_layout.addWidget(self.id_label)
        main_layout.addStretch()
        main_layout.addWidget(self.status_label)
        main_layout.addWidget(self.status_combo)

        main_layout.addWidget(self.rating_label)
        main_layout.addWidget(self.rating_combo)
        
        is_completed = (self.entry.status == LibraryStatus.COMPLETED)

        self.rating_label.setVisible(is_completed)
        self.rating_combo.setVisible(is_completed)
            

        self.status_combo.currentIndexChanged.connect(self.handle_status_changed)
        self.rating_combo.currentIndexChanged.connect(self.handle_rating_changed)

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
        