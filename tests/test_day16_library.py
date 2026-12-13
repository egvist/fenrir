
import os
import sqlite3

from datetime import datetime, timezone
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from mediaatlas.domain.enums import MediaType, LibraryStatus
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
    db_path = tmp_path / "test_day16.db"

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


def make_entry(external_id, status=LibraryStatus.PLANNED):
    return LibraryEntry(
        media_key=("igdb", MediaType.GAME, str(external_id)),
        status=status,
        rating=None,
        notes=None,
        added_at=datetime.now(timezone.utc),
        completed_at=(
            datetime.now(timezone.utc)
            if status == LibraryStatus.COMPLETED
            else None
        ),
    )


def displayed_ids(window):
    return [
        widget.text().split(" | ")[0]
        for widget in window.library_page.entry_widgets
    ]


def test_new_database_uses_text_external_id(repository, monkeypatch):
    from mediaatlas.storage.schema import get_connection

    conn = get_connection()
    try:
        columns = conn.execute(
            "PRAGMA table_info(library_entries)"
        ).fetchall()

        types = {row[1]: row[2] for row in columns}

        assert types["external_id"].upper() == "TEXT"
        assert "completed_at" in types
    finally:
        conn.close()


def test_legacy_migration_preserves_data(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy.db"

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE library_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                external_id INTEGER NOT NULL,
                media_type TEXT NOT NULL,
                status TEXT NOT NULL,
                rating INTEGER,
                notes TEXT,
                added_at TEXT NOT NULL,
                UNIQUE(source, external_id, media_type)
            )
        """)

        conn.execute("""
            INSERT INTO library_entries (
                source, external_id, media_type,
                status, rating, notes, added_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "igdb",
            1942,
            MediaType.GAME.value,
            LibraryStatus.PLANNED.value,
            None,
            None,
            datetime.now(timezone.utc).isoformat(),
        ))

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
    initialize_database()

    with test_connection() as conn:
        columns = conn.execute(
            "PRAGMA table_info(library_entries)"
        ).fetchall()

        types = {row[1]: row[2] for row in columns}

        assert types["external_id"].upper() == "TEXT"
        assert "completed_at" in types

        rows = conn.execute(
            "SELECT external_id FROM library_entries"
        ).fetchall()

        assert rows == [("1942",)]

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        assert integrity == "ok"

    entry = LibraryRepository().get_entry(
        ("igdb", MediaType.GAME, "1942")
    )

    assert entry is not None
    assert entry.media_key[2] == "1942"
    assert entry.status == LibraryStatus.PLANNED


def test_library_displays_saved_entries(window, repository):
    repository.add_entry(make_entry("100"))
    repository.add_entry(make_entry("200"))

    window.show_my_library()

    assert len(window.library_page.entry_widgets) == 2

    texts = displayed_ids(window)

    assert "Game ID: 100" in texts
    assert "Game ID: 200" in texts
    assert window.library_page.empty_label.isHidden()


def test_status_filtering(window, repository):
    repository.add_entry(
        make_entry("100", LibraryStatus.PLANNED)
    )
    repository.add_entry(
        make_entry("200", LibraryStatus.IN_PROGRESS)
    )
    repository.add_entry(
        make_entry("300", LibraryStatus.COMPLETED)
    )

    window.show_my_library()

    combo = window.library_page.status_combo

    # All Statuses
    assert len(window.library_page.entry_widgets) == 3

    # Planned
    combo.setCurrentIndex(1)
    assert displayed_ids(window) == ["Game ID: 100"]

    # In Progress
    combo.setCurrentIndex(2)
    assert displayed_ids(window) == ["Game ID: 200"]

    # Completed
    combo.setCurrentIndex(3)
    assert displayed_ids(window) == ["Game ID: 300"]

    # Back to All Statuses
    combo.setCurrentIndex(0)
    assert len(window.library_page.entry_widgets) == 3


def test_empty_state(window):
    window.show_my_library()

    assert len(window.library_page.entry_widgets) == 0
    assert not window.library_page.empty_label.isHidden()


def test_library_refreshes_when_reopened(window, repository):
    window.show_my_library()

    assert len(window.library_page.entry_widgets) == 0

    repository.add_entry(make_entry("400"))

    window.show_my_library()

    assert displayed_ids(window) == ["Game ID: 400"]


def test_refresh_does_not_duplicate_widgets(window, repository):
    repository.add_entry(make_entry("500"))

    window.show_my_library()
    window.refresh_library()
    window.refresh_library()

    assert len(window.library_page.entry_widgets) == 1
    assert displayed_ids(window) == ["Game ID: 500"]
