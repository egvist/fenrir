from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Signal
from mediaatlas.domain.models import MediaItem

class GameDetailPage(QWidget):

    back_requested = Signal()
    add_to_library_requested = Signal(object)
    
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.current_game: MediaItem | None = None

    def setup_ui(self):
        layout = QVBoxLayout(self)
        self.title_label = QLabel()
        self.genres_label = QLabel()
        self.release_label = QLabel()
        self.description_label = QLabel()
        self.critic_rating_label = QLabel()
        self.critic_reviews_label = QLabel()
        self.back_button = QPushButton()
        self.back_button.setText("Back")
        self.description_label.setWordWrap(True)
        self.add_to_library_button = QPushButton("Add to Library")
        
        self.back_button.clicked.connect(self.back_requested.emit)
        self.add_to_library_button.clicked.connect(self.handle_add_to_library)

        layout.addWidget(self.title_label)
        layout.addWidget(self.add_to_library_button)
        layout.addWidget(self.critic_rating_label)
        layout.addWidget(self.critic_reviews_label)
        layout.addWidget(self.genres_label)
        layout.addWidget(self.release_label)
        layout.addWidget(self.description_label)

        layout.addStretch()

        layout.addWidget(self.back_button)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 24, 24, 24)   
        self.title_label.setStyleSheet(
            "font-size: 26px; font-weight: bold;"
        )


        
    def set_game(self, game: MediaItem) -> None:
        self.current_game = game
        self.title_label.setText(game.title)
        genres_text = (
            ", ".join(game.genres)
            if game.genres
            else "Unknown genre"
        )
        self.genres_label.setText(genres_text)
        if game.release_date is not None:
            self.release_label.setText(game.release_date.isoformat())
        else:
            self.release_label.setText("Release date unknown")
        if game.description is None:
            self.description_label.setText("No description available")
        else:
            self.description_label.setText(game.description)

        if game.critic_rating is not None:
            self.critic_rating_label.setText(f"{game.critic_rating:.1f} / 100")
        else:
            self.critic_rating_label.setText("Not Rated")

        if game.critic_rating_count is not None:
            self.critic_reviews_label.setText(f"({game.critic_rating_count} reviews)")
        else:
            self.critic_reviews_label.setText("No reviews available")

    def handle_add_to_library(self):
        if self.current_game is None:
            return
        self.add_to_library_requested.emit(self.current_game)

    def set_library_state(self, is_saved: bool) -> None:
        if is_saved:
            self.add_to_library_button.setText("Already in Library")
            self.add_to_library_button.setEnabled(False)
        else:
            self.add_to_library_button.setText("Add to Library")
            self.add_to_library_button.setEnabled(True)