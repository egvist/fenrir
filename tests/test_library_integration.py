
import os
import sqlite3
from datetime import datetime, timezone
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from mediaatlas.domain.enums import LibraryStatus, MediaType
from mediaatlas.domain.models import LibraryEntry, MediaItem
from mediaatlas.gui.main_window import MainWindow
from mediaatlas.storage.library_repository import LibraryRepository
from mediaatlas.storage.schema import initialize_database


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


@pytest.fixture
def repository(tmp_path, monkeypatch):
    db_path = tmp_path / "test_library.db"

    def test_connection():
        return sqlite3.connect(db_path)

    monkeypatch.setattr(
        "mediaatlas.storage.schema.get_connection",
        test_connection
    )
    monkeypatch.setattr(
        "mediaatlas.storage.library_repository.get_connection",
        test_connection
    )

    initialize_database()
    return LibraryRepository()


@pytest.fixture
def window(qapp, repository):
    # Prevent an automatic IGDB request
    with patch.object(MainWindow, "load_initial_games"):
        win = MainWindow(
            igdb_client=None,
            library_repository=repository
        )

    yield win

    win.close()


def make_game(external_id=100):
    return MediaItem(
        source="igdb",
        external_id=str(external_id),
        media_type=MediaType.GAME,
        title=f"Test Game {external_id}",
        description="A test game.",
        cover_url=None,
        release_date=None,
        genres=[]
    )


# Test 1: New game

def test_unsaved_game_shows_add_button(window):
    game = make_game()

    window.open_game_detail(game)

    button = window.detail_page.add_to_library_button

    assert button.text() == "Add to Library"
    assert button.isEnabled()


# Test 2: Button actually saves to SQLite

def test_add_button_saves_game(window, repository):
    game = make_game()

    window.open_game_detail(game)
    window.detail_page.add_to_library_button.click()

    key = ("igdb", MediaType.GAME, 100)
    saved = repository.get_entry(key)

    assert isinstance(saved, LibraryEntry)
    assert saved.status == LibraryStatus.PLANNED
    assert saved.rating is None
    assert saved.completed_at is None
    assert saved.added_at.tzinfo is not None

    button = window.detail_page.add_to_library_button

    assert button.text() == "Already in Library"
    assert not button.isEnabled()


# Test 3: Existing game and switching

def test_button_state_changes_between_games(
    window, repository
):
    game1 = make_game(100)
    game2 = make_game(200)

    repository.add_entry(
        LibraryEntry(
            media_key=("igdb", MediaType.GAME, 100),
            status=LibraryStatus.PLANNED,
            added_at=datetime.now(timezone.utc)
        )
    )

    window.open_game_detail(game1)

    button = window.detail_page.add_to_library_button
    assert button.text() == "Already in Library"
    assert not button.isEnabled()

    window.open_game_detail(game2)

    assert button.text() == "Add to Library"
    assert button.isEnabled()

    window.open_game_detail(game1)

    assert button.text() == "Already in Library"
    assert not button.isEnabled()


# Test 4: Prevent duplicate entries

def test_duplicate_game_is_not_added_twice(
    window, repository
):
    game = make_game()

    window.open_game_detail(game)

    window.handle_add_to_library(game)
    window.handle_add_to_library(game)

    entries = repository.get_all_entries()

    assert len(entries) == 1
    assert entries[0].media_key == (
        "igdb", MediaType.GAME, "100"
    )


# Test 5: Data persists across repository instances

def test_saved_game_persists(window):
    game = make_game()

    window.open_game_detail(game)
    window.detail_page.add_to_library_button.click()

    another_repository = LibraryRepository()

    saved = another_repository.get_entry(
        ("igdb", MediaType.GAME, 100)
    )

    assert saved is not None
    assert saved.status == LibraryStatus.PLANNED
