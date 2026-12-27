from PySide6.QtWidgets import QWidget, QLabel, QComboBox, QVBoxLayout, QScrollArea
from mediaatlas.domain.enums import LibraryStatus
from mediaatlas.domain.models import LibraryEntry
from PySide6.QtCore import Qt, Signal
from mediaatlas.gui.widgets.library_entry_widget import LibraryEntryWidget

class MyLibraryPage(QWidget):

    status_change_requested = Signal(object, object)
    rating_change_requested = Signal(object, object)
    remove_requested = Signal(object)
    open_detail_requested = Signal(object)

    def __init__(self):
        super().__init__()
        self.entry_widgets = []
        self.setup_ui()
        

    def setup_ui(self):
        main_layout = QVBoxLayout(self)

        self.title_label = QLabel("My Library")
        self.description_label = QLabel("Your personal game collection")

        self.empty_label = QLabel("No games displayed yet")

        self.entries_container = QWidget()
        self.entries_layout = QVBoxLayout(self.entries_container)
        self.entries_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.entries_layout.addWidget(self.empty_label)

    
        self.status_combo = QComboBox()
        self.status_combo.addItem("All Statuses", None)
        self.status_combo.addItem("Planned", LibraryStatus.PLANNED)
        self.status_combo.addItem("In Progress", LibraryStatus.IN_PROGRESS)
        self.status_combo.addItem("Completed", LibraryStatus.COMPLETED)


        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.entries_container)

        main_layout.addWidget(self.title_label)
        main_layout.addWidget(self.description_label)
        main_layout.addWidget(self.status_combo)
        main_layout.addWidget(self.scroll_area)

    def set_entries(self, entries: list[LibraryEntry]) -> None:
        for widget in self.entry_widgets:
            self.entries_layout.removeWidget(widget)
            widget.deleteLater()
        self.entry_widgets.clear()
        self.empty_label.setVisible(not entries)

        for entry in entries:
            entry_widget = LibraryEntryWidget(entry)
            entry_widget.status_changed.connect(self.status_change_requested.emit)
            entry_widget.rating_changed.connect(self.rating_change_requested.emit)
            entry_widget.remove_requested.connect(self.remove_requested.emit)
            entry_widget.open_detail_requested.connect(self.open_detail_requested.emit)
            self.entries_layout.addWidget(entry_widget)
            self.entry_widgets.append(entry_widget)
