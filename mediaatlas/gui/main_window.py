from datetime import datetime, timezone

from PySide6.QtWidgets import (
    QMainWindow,
    QSpinBox,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QScrollArea,
    QGridLayout,
    QStackedWidget,
    QComboBox,
    QMessageBox,
)

from PySide6.QtNetwork import QNetworkAccessManager
from PySide6.QtCore import QThread, Slot, Qt, QTimer

from mediaatlas.domain.enums import GameSort, LibraryStatus
from mediaatlas.gui.workers import GameLoadWorker, GameDetailWorker
from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.models import MediaItem
from mediaatlas.gui.widgets.game_card import GameCard
from mediaatlas.gui.pages.game_detail_page import GameDetailPage
from mediaatlas.api.platforms import PLATFORM_IDS
from mediaatlas.storage.library_repository import LibraryRepository
from mediaatlas.domain.models import LibraryEntry
from mediaatlas.gui.pages.my_library_page import MyLibraryPage

class MainWindow(QMainWindow):

    def __init__(self, igdb_client: IGDBClient, library_repository: LibraryRepository | None = None):
        super().__init__()

        self.current_page = 1
        self.page_size = 20
        self.active_query: str | None = None
        self.applied_platform_id: int | None = None
        self.applied_release_year: int | None = None

        self.applied_min_critic_rating: float | None = None
        self.applied_min_critic_reviews: int | None = None

        self._detail_origin = "discover"
        self._detail_thread = None
        self._detail_worker = None
        self._detail_loading = False
        self._detail_requested_key = None
        self._active_detail_key = None


        self.igdb_client = igdb_client
        self.library_repository = (library_repository if library_repository is not None else LibraryRepository())
        self.image_manager = QNetworkAccessManager(self)

        self.setWindowTitle("MediaAtlas")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)

        self._search_running = False

        # Page navigation
        self.content_stack = QStackedWidget()
        self._game_cards = []

        self.discover_page = self.create_discover_page()
        self.detail_page = GameDetailPage()
        self.library_page = MyLibraryPage()


        self.content_stack.addWidget(self.discover_page)
        self.content_stack.addWidget(self.detail_page)
        self.content_stack.addWidget(self.library_page)

        self.content_stack.setCurrentWidget(self.discover_page)

        self.setup_ui()
        QTimer.singleShot(0, self.load_initial_games)

    def setup_ui(self):
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)

        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = self.create_sidebar()

        main_layout.addWidget(sidebar, 1)
        main_layout.addWidget(self.content_stack, 4)

        self.setCentralWidget(central_widget)

        # Navigation signals
        self.detail_page.back_requested.connect(self.handle_detail_back)
        self.detail_page.add_to_library_requested.connect(self.handle_add_to_library)
        self.library_page.status_combo.currentIndexChanged.connect(self.refresh_library)

        self.library_page.status_change_requested.connect(self.handle_library_status_change)
        self.library_page.rating_change_requested.connect(self.handle_library_rating_change)
        self.library_page.remove_requested.connect(self.handle_library_remove)
        self.library_page.open_detail_requested.connect(self.handle_library_open_detail)


    @Slot()
    def handle_detail_back(self):
        if self._detail_origin == "library":
            self.show_my_library()
        else:
            self.show_discover()

    @Slot(object)
    def handle_detail_result(self, game: MediaItem | None):

        if game is None:
            self.statusBar().showMessage(
                "Game not found on IGDB. Showing saved information.",
                5000,
            )
            return

        if self.content_stack.currentWidget() is not self.detail_page:
            return

        if self._detail_origin != "library":
            return

        received_key = (
            game.source,
            game.media_type,
            game.external_id,
        )

        if received_key != self._detail_requested_key:
            return

        if received_key != self._active_detail_key:
            return

        self.detail_page.set_game(game)

        self.detail_page.set_library_state(True)

    @Slot(str)
    def handle_detail_error(self, message: str):

        if (
            self.content_stack.currentWidget() is self.detail_page
            and self._detail_origin == "library"
            and self._detail_requested_key == self._active_detail_key
        ):
            self.statusBar().showMessage(
                f"Could not load full game details: {message}",
                5000,
            )

    @Slot()
    def handle_detail_thread_finished(self):

        self._detail_loading = False
        self._detail_worker = None
        self._detail_thread = None
        self._detail_requested_key = None

    @Slot(object)
    def handle_library_open_detail(self, media_key):

        lib_entry = self.library_repository.get_entry(media_key=media_key)

        if lib_entry is None:
            return
        
        source, media_type, external_id = lib_entry.media_key

        game = MediaItem(
            source=source,
            external_id=external_id,
            media_type=media_type,
            title=lib_entry.title or f"Game ID: {external_id}",
            cover_url=lib_entry.cover_url,
        )

        self.open_game_detail(game)

        if self.igdb_client is None or self._detail_loading:
            return

        self._detail_loading = True
        self._detail_requested_key = media_key

        self._detail_thread = QThread()

        self._detail_worker = GameDetailWorker(
            client=self.igdb_client,
            external_id=external_id,
        )

        self._detail_worker.moveToThread(
            self._detail_thread
        )

        self._detail_thread.started.connect(
            self._detail_worker.run
        )

        self._detail_worker.result_ready.connect(
            self.handle_detail_result
        )

        self._detail_worker.error.connect(
            self.handle_detail_error
        )

        self._detail_worker.finished.connect(
            self._detail_thread.quit
        )

        self._detail_worker.finished.connect(
            self._detail_worker.deleteLater
        )

        self._detail_thread.finished.connect(
            self._detail_thread.deleteLater
        )

        self._detail_thread.finished.connect(
            self.handle_detail_thread_finished
        )

        self._detail_thread.start()

    @Slot(object)
    def handle_library_remove(self, media_key):
        lib_entry = self.library_repository.get_entry(media_key=media_key)
        if lib_entry is None:
            return
        
        display_title = lib_entry.title or f"Game ID: {lib_entry.media_key[2]}"
        answer = QMessageBox.question(
            self, 
            "Delete Item", 
            f"Are you sure you want to remove '{display_title}' ?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed_bool = self.library_repository.remove_entry(media_key=media_key)
        if removed_bool:
            self.refresh_library()


    @Slot(object, object)
    def handle_library_rating_change(self, media_key, new_rating: int | None):
        lib_entry = self.library_repository.get_entry(media_key=media_key)
        if lib_entry is None:
            return
        if lib_entry.status != LibraryStatus.COMPLETED:
            return
        if new_rating is not None:
            if not 1 <= new_rating <= 10:
                return
        if new_rating == lib_entry.rating:
            return
        lib_entry.rating = new_rating

        if self.library_repository.update_entry(lib_entry):
            self.refresh_library()

    @Slot(object, object)
    def handle_library_status_change(self, media_key, new_status: LibraryStatus):

        new_status = LibraryStatus(new_status)
        lib_entry = self.library_repository.get_entry(media_key=media_key)

        if lib_entry is None:
            return
        
        if lib_entry.status == new_status:
            return
        
        if new_status == LibraryStatus.COMPLETED:
            lib_entry.completed_at = datetime.now(timezone.utc)
        else:
            lib_entry.completed_at = None
            lib_entry.rating = None

        lib_entry.status = new_status
        
        if self.library_repository.update_entry(lib_entry):
            self.refresh_library()

    @Slot(object)
    def handle_add_to_library(self, game: MediaItem):
        media_key = (
            game.source,
            game.media_type,
            game.external_id
        )

        existing = self.library_repository.get_entry(media_key)

        if existing is not None:
            self.detail_page.set_library_state(True)
            return

        entry = LibraryEntry(
            media_key=media_key,
            status=LibraryStatus.PLANNED,
            rating=None,
            notes="",
            added_at=datetime.now(timezone.utc),
            completed_at=None,
            title=game.title,
            cover_url=game.cover_url
        )

        self.library_repository.add_entry(entry)
        self.detail_page.set_library_state(True)
        



    def create_sidebar(self):
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")

        sidebar.setMinimumWidth(190)
        sidebar.setMaximumWidth(280)

        sidebar.setStyleSheet("""
            QWidget#sidebar {
                background-color: #282828;
            }

            QWidget#sidebar QPushButton {
                text-align: left;
                padding-left: 16px;
            }
        """)

        v_layout = QVBoxLayout(sidebar)
        v_layout.setSpacing(8)
        v_layout.setContentsMargins(12, 16, 12, 16)

        # Application title
        app_title = QLabel("MediaAtlas")
        app_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; padding: 8px;"
        )
        v_layout.addWidget(app_title)

        # Discover navigation
        self.discover_button = QPushButton("Discover")
        self.discover_button.setFixedHeight(52)

        self.discover_button.clicked.connect(self.show_discover)
        

        v_layout.addWidget(self.discover_button)

        # Push My Library to the bottom
        v_layout.addStretch()

        # My Library navigation
        self.library_button = QPushButton("My Library")
        self.library_button.setFixedHeight(52)
        self.library_button.clicked.connect(self.show_my_library)

        v_layout.addWidget(self.library_button)

        return sidebar

    def create_discover_page(self):
        content_area = QWidget()
        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Top Rated", GameSort.TOP_RATED)
        self.sort_combo.addItem("Newest First", GameSort.NEWEST)
        self.sort_combo.addItem("Oldest First", GameSort.OLDEST)
        self.sort_combo.addItem("Name: A-Z", GameSort.NAME_ASC)
        self.sort_combo.addItem("Name: Z-A", GameSort.NAME_DESC)
        self.sort_combo.currentIndexChanged.connect(self.handle_sort_changed)

        self.sort_by = QLabel()
        self.sort_by.setText("Sort by: ")

        self.sorting_field = QHBoxLayout()

        self.sorting_field.addWidget(self.sort_by)
        self.sorting_field.addWidget(self.sort_combo)
        self.sorting_field.addStretch()

        self.min_rating_spin = QSpinBox()
        self.min_rating_spin.setRange(-1, 100)
        self.min_rating_spin.setSpecialValueText("Any rating")
        self.min_rating_spin.setValue(-1)
        self.min_rating_spin.setKeyboardTracking(False)

        self.min_reviews_combo = QComboBox()
        self.min_reviews_combo.addItem("Default", None)
        self.min_reviews_combo.addItem("0 reviews", 0)
        self.min_reviews_combo.addItem("1 review", 1)
        self.min_reviews_combo.addItem("3 reviews", 3)
        self.min_reviews_combo.addItem("5 reviews", 5)
        self.min_reviews_combo.addItem("7 reviews", 7)
        self.min_reviews_combo.addItem("10 reviews", 10)


        self.platform_combo = QComboBox()
        self.platform_combo.addItem("All Platforms", None)
        for platform, idx in PLATFORM_IDS.items():
            self.platform_combo.addItem(platform, idx)

        self.release_year_spin = QSpinBox()
        self.release_year_spin.setRange(1969, 2100)
        self.release_year_spin.setSpecialValueText("Any year")
        self.release_year_spin.setValue(1969)
        self.release_year_spin.setKeyboardTracking(False)

        filtering_field = QHBoxLayout()
        filtering_field.addWidget(QLabel("Platform:"))
        filtering_field.addWidget(self.platform_combo)

        filtering_field.addWidget(QLabel("Release Year:"))
        filtering_field.addWidget(self.release_year_spin)

        filtering_field.addWidget(QLabel("Minimum rating:"))
        filtering_field.addWidget(self.min_rating_spin)

        filtering_field.addWidget(QLabel("Minimum reviews:"))
        filtering_field.addWidget(self.min_reviews_combo)

        self.min_rating_spin.lineEdit().returnPressed.connect(
            self.handle_search
        )

        self.release_year_spin.lineEdit().returnPressed.connect(
            self.handle_search
        )



        #Page buttons
        pagination_layout = QHBoxLayout()
        self.previous_button = QPushButton("Previous")
        self.next_button = QPushButton("Next")
        self.page_label = QLabel("Page 1")

        pagination_layout.addStretch()
        pagination_layout.addWidget(self.previous_button)
        pagination_layout.addWidget(self.page_label)
        pagination_layout.addWidget(self.next_button)
        pagination_layout.addStretch()

        # Results grid
        self.results_container = QWidget()

        self.results_grid = QGridLayout(self.results_container)
        self.results_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.results_grid.setSpacing(12)
        self.results_grid.setContentsMargins(8, 8, 8, 8)

        # Scroll area
        self.results_scroll_area = QScrollArea()
        self.results_scroll_area.setWidgetResizable(True)
        self.results_scroll_area.setWidget(self.results_container)

        # Main content layout
        v_layout = QVBoxLayout(content_area)
        v_layout.setSpacing(8)
        v_layout.setContentsMargins(24, 24, 24, 24)

        # Page title
        title = QLabel("Discover Games")
        title.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )

        description = QLabel("Discover your next favorite game")

        v_layout.addWidget(title)
        v_layout.addWidget(description)

        # Search bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search any games...")

        self.search_button = QPushButton("Search")

        search_field = QHBoxLayout()
        search_field.addWidget(self.search_input)
        search_field.addWidget(self.search_button)

        self.search_button.clicked.connect(self.handle_search)
        self.search_input.returnPressed.connect(self.handle_search)

        v_layout.addLayout(search_field)

        # Search status
        self.result_label = QLabel(
            "Search for a game to get started."
        )
        self.result_label.setWordWrap(True)

        v_layout.addLayout(self.sorting_field)
        v_layout.addLayout(filtering_field)
        v_layout.addWidget(self.result_label)

        self.next_button.clicked.connect(self.next_page)
        self.previous_button.clicked.connect(self.previous_page)

        # Game cards
        v_layout.addWidget(self.results_scroll_area, 1)
        v_layout.addLayout(pagination_layout)
        self.previous_button.setEnabled(False)

        return content_area

    def handle_search(self):

        if self._search_running:
            return

        self.min_rating_spin.interpretText()
        self.release_year_spin.interpretText()

        query = self.search_input.text().strip()

        self.active_query = query if query else None
        self.current_page = 1

        rating = self.min_rating_spin.value()
        self.applied_release_year = self.release_year_spin.value() if self.release_year_spin.value() != 1969 else None

        self.applied_min_critic_rating = (None if rating == -1 else rating)

        self.applied_min_critic_reviews = (self.min_reviews_combo.currentData())

        self.applied_platform_id = (self.platform_combo.currentData())

        sort_mode = GameSort(self.sort_combo.currentData())

        self.start_loading(query=self.active_query, sort_mode=sort_mode, page=self.current_page)

    @Slot(object)
    def show_search_result(self, games: list[MediaItem]):

        self.page_label.setText(f"Page {self.current_page}")
        self.previous_button.setEnabled(self.current_page > 1)
        self.next_button.setEnabled(len(games) == self.page_size)

        self.clear_results()

        if not games:
            message = (
                "No games found."
                if self.current_page == 1
                else "No more games."
            )
            self.result_label.setText(message)
            return

        self.result_label.setText(
            f"Games found: {len(games)}"
        )

        for game in games:
            game_card = GameCard(game, self.image_manager)

            game_card.clicked.connect(self.open_game_detail)

            self._game_cards.append(game_card)

        self.layout_game_cards()
        self.results_scroll_area.verticalScrollBar().setValue(0)

    @Slot(object)
    def open_game_detail(self, game: MediaItem):

        if self.content_stack.currentWidget() is self.library_page:
            self._detail_origin = "library"
        else:
            self._detail_origin = "discover"

        self._active_detail_key = (
            game.source,
            game.media_type,
            game.external_id,
        )

        self.detail_page.set_game(game)

        media_key = (
            game.source,
            game.media_type,
            game.external_id,
        )

        entry = self.library_repository.get_entry(
            media_key=media_key
        )

        self.detail_page.set_library_state(
            entry is not None
        )

        self.content_stack.setCurrentWidget(
            self.detail_page
        )

    @Slot()
    def show_discover(self):
        self.content_stack.setCurrentWidget(
            self.discover_page
        )

    @Slot()
    def on_search_finished(self):
        self._search_running = False
        self.search_button.setEnabled(True)
        self.search_input.setEnabled(True)
        self.sort_combo.setEnabled(True)
        self.min_rating_spin.setEnabled(True)
        self.min_reviews_combo.setEnabled(True)
        self.platform_combo.setEnabled(True)
        self.release_year_spin.setEnabled(True)

        self._search_worker = None
        self._search_thread = None

    @Slot(str)
    def show_search_error(self, message: str):
        self.previous_button.setEnabled(self.current_page > 1)
        self.next_button.setEnabled(False)
        self.result_label.setText(f"Search failed: {message}")

    def clear_results(self):
        while self.results_grid.count():
            item = self.results_grid.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()
        self._game_cards.clear()

    def start_loading(self, query:  str | None = None, sort_mode: GameSort = GameSort.TOP_RATED, page: int = 1):

        if self._search_running:
            return

        self._search_running = True

        self.clear_results()

        if query is None:
            self.result_label.setText("Loading games...")
        else:
            self.result_label.setText("Searching...")

        self.search_button.setEnabled(False)
        self.search_input.setEnabled(False)
        self.sort_combo.setEnabled(False)
        self.previous_button.setEnabled(False)
        self.next_button.setEnabled(False)
        self.min_rating_spin.setEnabled(False)
        self.min_reviews_combo.setEnabled(False)
        self.platform_combo.setEnabled(False)
        self.release_year_spin.setEnabled(False)

        self._search_thread = QThread()

        self._search_worker = GameLoadWorker(
            client=self.igdb_client,
            query=query,
            sort_mode=sort_mode,
            page=page,
            page_size=self.page_size,
            min_critic_rating=self.applied_min_critic_rating,
            min_critic_reviews=self.applied_min_critic_reviews,
            platform_id=self.applied_platform_id,
            release_year=self.applied_release_year
        )

        self._search_worker.moveToThread(self._search_thread)

        # Start search
        self._search_thread.started.connect(
            self._search_worker.run
        )

        # Results and errors
        self._search_worker.result_ready.connect(
            self.show_search_result
        )

        self._search_worker.error.connect(
            self.show_search_error
        )

        # Cleanup
        self._search_worker.finished.connect(
            self._search_thread.quit
        )

        self._search_worker.finished.connect(
            self._search_worker.deleteLater
        )

        self._search_thread.finished.connect(
            self.on_search_finished
        )

        self._search_thread.finished.connect(
            self._search_thread.deleteLater
        )

        self._search_thread.start()


    def load_initial_games(self):
        self.start_loading(None)


    def resizeEvent(self, event):
        super().resizeEvent(event)

        QTimer.singleShot(0, self.layout_game_cards)


    def layout_game_cards(self):
        if not self._game_cards:
            return

        viewport_width = self.results_scroll_area.viewport().width()

        left, top, right, bottom = self.results_grid.getContentsMargins()

        available_width = viewport_width - left - right

        target_card_width = 250
        spacing = 12

        
        columns = max(
            1,
            (available_width + spacing) // (target_card_width + spacing)
        )

        card_width = (
            available_width - (columns - 1) * spacing
        ) // columns

       
        while self.results_grid.count():
            self.results_grid.takeAt(0)

        
        for column in range(self.results_grid.columnCount()):
            self.results_grid.setColumnStretch(column, 0)

        
        for column in range(columns):
            self.results_grid.setColumnStretch(column, 1)

       
        for index, card in enumerate(self._game_cards):
            row, column = divmod(index, columns)

            card.setFixedWidth(card_width)

            self.results_grid.addWidget(card, row, column)

    @Slot(int)
    def handle_sort_changed(self, index: int):
        sort_mode = GameSort(self.sort_combo.currentData())
        self.search_input.clear()

        self.active_query = None
        self.current_page = 1

        self.start_loading(None, sort_mode)


    @Slot()
    def next_page(self):
        if self._search_running:
            return
        self.current_page += 1
        self.start_loading(query=self.active_query, sort_mode=GameSort(self.sort_combo.currentData()), page=self.current_page)

    @Slot()
    def previous_page(self):
        if self._search_running:
            return
        if self.current_page == 1:
            return

        self.current_page -= 1
        self.start_loading(query=self.active_query, sort_mode=GameSort(self.sort_combo.currentData()), page=self.current_page)

    @Slot()
    def show_my_library(self):
        self.refresh_library()
        self.content_stack.setCurrentWidget(self.library_page)

    def refresh_library(self):
        entries = self.library_repository.get_all_entries()
        selected_status = self.library_page.status_combo.currentData()
        if selected_status is not None:
            selected_status = LibraryStatus(selected_status)

        match selected_status:
            case LibraryStatus.COMPLETED:
                filtered_entries = [entry for entry in entries if entry.status == LibraryStatus.COMPLETED]
            case LibraryStatus.IN_PROGRESS:
                filtered_entries = [entry for entry in entries if entry.status == LibraryStatus.IN_PROGRESS]
            case LibraryStatus.PLANNED:
                filtered_entries = [entry for entry in entries if entry.status == LibraryStatus.PLANNED]
            case None:
                filtered_entries = entries
            case _:
                filtered_entries = []

        self.library_page.set_entries(filtered_entries)
