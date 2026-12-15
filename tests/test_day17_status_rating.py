
import os
import sqlite3

from datetime import datetime, timezone
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from mediaatlas.domain.enums import LibraryStatus, MediaType
from mediaatlas.domain.models import LibraryEntry
from mediaatlas.gui.main_window import MainWindow
from mediaatlas.storage.library_repository import LibraryRepository
from mediaatlas.storage.schema import initialize_database


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


@pytest.fixture
def repository(tmp_path, monkeypatch):
    db_path = tmp_path / "day17.db"

    def test_connection():
        return sqlite3.connect(db_path)

    monkeypatch.setattr(
        "mediaatlas.storage.schema.get_connection",
        test_connection,
    )
    monkeypatch.setattr(
        "mediaatlas.storage.library_repository.get_connection",
        test_connection,
    )

    initialize_database()
    return LibraryRepository()


@pytest.fixture
def window(qapp, repository):
    with patch.object(MainWindow, "load_initial_games"):
        win = MainWindow(
            igdb_client=None,
            library_repository=repository,
        )

    yield win
    win.close()


def make_entry(
    external_id="100",
    status=LibraryStatus.PLANNED,
    rating=None,
):
    return LibraryEntry(
        media_key=("igdb", MediaType.GAME, str(external_id)),
        status=status,
        rating=rating,
        notes=None,
        added_at=datetime.now(timezone.utc),
        completed_at=(
            datetime.now(timezone.utc)
            if status == LibraryStatus.COMPLETED
            else None
        ),
    )


def get_saved(repository, external_id="100"):
    return repository.get_entry(
        ("igdb", MediaType.GAME, str(external_id))
    )


def change_status(window, status_name):
    widget = window.library_page.entry_widgets[0]
    index = widget.status_combo.findText(status_name)

    assert index != -1
    widget.status_combo.setCurrentIndex(index)


def change_rating(window, rating):
    widget = window.library_page.entry_widgets[0]
    index = widget.rating_combo.findData(rating)

    assert index != -1
    widget.rating_combo.setCurrentIndex(index)


# TEST 1: Planned -> In Progress

def test_status_change_to_in_progress(window, repository):
    repository.add_entry(make_entry())

    window.show_my_library()
    change_status(window, "In Progress")

    saved = get_saved(repository)

    assert saved.status == LibraryStatus.IN_PROGRESS
    assert saved.completed_at is None
    assert saved.rating is None


# TEST 2: Planned -> Completed

def test_completed_sets_completion_date(window, repository):
    repository.add_entry(make_entry())

    window.show_my_library()
    change_status(window, "Completed")

    saved = get_saved(repository)

    assert saved.status == LibraryStatus.COMPLETED
    assert saved.completed_at is not None
    assert saved.completed_at.tzinfo is not None


# TEST 3: Completed -> Planned

def test_leaving_completed_clears_rating_and_date(
    window, repository
):
    repository.add_entry(
        make_entry(
            status=LibraryStatus.COMPLETED,
            rating=8,
        )
    )

    window.show_my_library()
    change_status(window, "Planned")

    saved = get_saved(repository)

    assert saved.status == LibraryStatus.PLANNED
    assert saved.completed_at is None
    assert saved.rating is None


# TEST 4: Save personal rating

def test_rating_is_saved(window, repository):
    repository.add_entry(
        make_entry(status=LibraryStatus.COMPLETED)
    )

    window.show_my_library()
    change_rating(window, 8)

    saved = get_saved(repository)

    assert saved.rating == 8

    # UI should display the saved value after refresh
    widget = window.library_page.entry_widgets[0]
    assert widget.rating_combo.currentData() == 8


# TEST 5: Clear rating with Not Rated

def test_rating_can_be_cleared(window, repository):
    repository.add_entry(
        make_entry(
            status=LibraryStatus.COMPLETED,
            rating=9,
        )
    )

    window.show_my_library()
    change_rating(window, None)

    saved = get_saved(repository)

    assert saved.rating is None


# TEST 6: Uncompleted games cannot be rated

def test_cannot_rate_uncompleted_game(window, repository):
    repository.add_entry(make_entry())

    window.handle_library_rating_change(
        ("igdb", MediaType.GAME, "100"),
        9,
    )

    saved = get_saved(repository)
    assert saved.rating is None


# TEST 7: Reject invalid ratings

def test_invalid_ratings_are_rejected(window, repository):
    repository.add_entry(
        make_entry(
            status=LibraryStatus.COMPLETED,
            rating=7,
        )
    )

    key = ("igdb", MediaType.GAME, "100")

    window.handle_library_rating_change(key, 0)
    window.handle_library_rating_change(key, 11)

    saved = get_saved(repository)

    assert saved.rating == 7


# TEST 8: Status filtering updates immediately

def test_filter_updates_after_status_change(
    window, repository
):
    repository.add_entry(make_entry())

    combo = window.library_page.status_combo
    combo.setCurrentIndex(combo.findText("Planned"))

    window.show_my_library()

    assert len(window.library_page.entry_widgets) == 1

    change_status(window, "Completed")

    # Game no longer matches the Planned filter
    assert len(window.library_page.entry_widgets) == 0

    combo.setCurrentIndex(combo.findText("Completed"))

    assert len(window.library_page.entry_widgets) == 1


# TEST 9: Repeating Completed keeps the original date

def test_same_status_preserves_completion_date(
    window, repository
):
    repository.add_entry(
        make_entry(
            status=LibraryStatus.COMPLETED,
            rating=9,
        )
    )

    before = get_saved(repository)

    window.handle_library_status_change(
        before.media_key,
        LibraryStatus.COMPLETED,
    )

    after = get_saved(repository)

    assert after.completed_at == before.completed_at
    assert after.rating == 9


# TEST 10: Status and rating persist across repository instances

def test_changes_persist_after_repository_recreation(
    window, repository
):
    repository.add_entry(make_entry())

    window.show_my_library()
    change_status(window, "Completed")
    change_rating(window, 10)

    another_repository = LibraryRepository()
    saved = get_saved(another_repository)

    assert saved.status == LibraryStatus.COMPLETED
    assert saved.rating == 10
    assert saved.completed_at is not None
