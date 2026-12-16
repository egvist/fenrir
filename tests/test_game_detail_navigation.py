
import sqlite3
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from mediaatlas.gui.main_window import MainWindow
from mediaatlas.domain.models import MediaItem
from mediaatlas.domain.enums import MediaType
from mediaatlas.storage.schema import initialize_database
from mediaatlas.storage.library_repository import LibraryRepository


def test_game_detail_navigation(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])

    # 1. Test için geçici SQLite veritabanı oluştur.
    db_path = tmp_path / "navigation.db"

    def test_connection():
        return sqlite3.connect(db_path)

    # 2. Database bağlantılarını test veritabanına yönlendir.
    monkeypatch.setattr(
        "mediaatlas.storage.schema.get_connection",
        test_connection,
    )

    monkeypatch.setattr(
        "mediaatlas.storage.library_repository.get_connection",
        test_connection,
    )

    # 3. Güncel database şemasını oluştur.
    initialize_database()

    # 4. Test veritabanını kullanan repository oluştur.
    repository = LibraryRepository()

    # 5. Otomatik API yüklemesini engelle.
    with patch.object(MainWindow, "load_initial_games"):
        window = MainWindow(
            igdb_client=None,
            library_repository=repository,
        )

        game = MediaItem(
            source="igdb",
            external_id="123",
            media_type=MediaType.GAME,
            title="Elden Ring",
            description="An action RPG.",
        )

        try:
            window.show_search_result([game])

            window.show()
            app.processEvents()

            # Başlangıçta Discover sayfası görünmeli.
            assert (
                window.content_stack.currentWidget()
                is window.discover_page
            )

            # Oyun detaylarını aç.
            window.open_game_detail(game)

            assert (
                window.content_stack.currentWidget()
                is window.detail_page
            )

            assert window.detail_page.title_label.text() == "Elden Ring"

            # Back butonuna bas.
            window.detail_page.back_button.click()

            # Discover sayfasına dönmeli.
            assert (
                window.content_stack.currentWidget()
                is window.discover_page
            )

        finally:
            window.close()
            app.processEvents()
