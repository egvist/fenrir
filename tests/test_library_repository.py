
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from mediaatlas.domain.enums import LibraryStatus, MediaType
from mediaatlas.domain.models import LibraryEntry
from mediaatlas.storage.library_repository import LibraryRepository
from mediaatlas.storage.schema import initialize_database


BASE_DATE = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def repository(tmp_path, monkeypatch):
    """Create an isolated SQLite database for each test."""
    db_path = tmp_path / "test_library.db"

    def test_connection():
        return sqlite3.connect(db_path)

    # Replace production connections in both modules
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


def make_entry(
    external_id=100,
    source="igdb",
    status=LibraryStatus.PLANNED,
    rating=None,
    notes="Test game",
    added_at=None,
    completed_at=None
):
    return LibraryEntry(
        media_key=(source, MediaType.GAME, str(external_id)),
        status=status,
        rating=rating,
        notes=notes,
        added_at=added_at if added_at is not None else BASE_DATE,
        completed_at=completed_at
    )


# --- Schema ---

def test_initialize_database_is_idempotent(repository):
    initialize_database()
    assert repository.get_all_entries() == []


# --- Create / Read ---

def test_add_and_get_entry(repository):
    entry = make_entry()

    repository.add_entry(entry)
    saved = repository.get_entry(entry.media_key)

    assert isinstance(saved, LibraryEntry)
    assert saved.media_key == entry.media_key
    assert saved.status == LibraryStatus.PLANNED
    assert saved.rating is None
    assert saved.notes == "Test game"
    assert saved.added_at == BASE_DATE
    assert isinstance(saved.added_at, datetime)
    assert isinstance(saved.media_key[1], MediaType)


def test_duplicate_entry_rejected(repository):
    entry = make_entry()
    repository.add_entry(entry)

    with pytest.raises(sqlite3.IntegrityError):
        repository.add_entry(entry)

    assert len(repository.get_all_entries()) == 1


def test_composite_unique_allows_distinct_entries(repository):
    first = make_entry(external_id=100)
    second = make_entry(external_id=200)
    third = make_entry(external_id=100, source="other")

    repository.add_entry(first)
    repository.add_entry(second)
    repository.add_entry(third)

    assert len(repository.get_all_entries()) == 3


def test_get_entry_missing(repository):
    result = repository.get_entry(
        ("igdb", MediaType.GAME, 999999)
    )
    assert result is None


def test_get_all_entries_empty(repository):
    assert repository.get_all_entries() == []


def test_get_all_entries_order(repository):
    old = make_entry(
        external_id=101,
        added_at=BASE_DATE
    )
    new = make_entry(
        external_id=102,
        added_at=BASE_DATE + timedelta(days=1)
    )
    same_time = make_entry(
        external_id=103,
        added_at=BASE_DATE + timedelta(days=1)
    )

    repository.add_entry(old)
    repository.add_entry(new)
    repository.add_entry(same_time)

    entries = repository.get_all_entries()

    assert [entry.media_key[2] for entry in entries] == [
        "103", "102", "101"
    ]


# --- Delete ---

def test_remove_existing_entry(repository):
    entry = make_entry()
    repository.add_entry(entry)

    assert repository.remove_entry(entry.media_key) is True
    assert repository.get_entry(entry.media_key) is None


def test_remove_missing_entry(repository):
    key = ("igdb", MediaType.GAME, 999999)

    assert repository.remove_entry(key) is False


# --- Update ---

def test_update_existing_entry(repository):
    original = make_entry()
    repository.add_entry(original)

    updated = make_entry(
        status=LibraryStatus.COMPLETED,
        rating=9,
        notes="Finished this game!"
    )

    assert repository.update_entry(updated) is True

    saved = repository.get_entry(original.media_key)

    assert saved is not None
    assert saved.status == LibraryStatus.COMPLETED
    assert saved.rating == 9
    assert type(saved.rating) is int
    assert saved.notes == "Finished this game!"
    assert saved.added_at == original.added_at


def test_update_missing_entry(repository):
    missing = make_entry(
        external_id=999999,
        status=LibraryStatus.COMPLETED,
        rating=8
    )

    assert repository.update_entry(missing) is False
    assert repository.get_entry(missing.media_key) is None


# --- Persistence ---

def test_entries_survive_repository_recreation(repository):
    entry = make_entry()
    repository.add_entry(entry)

    another_repository = LibraryRepository()
    saved = another_repository.get_entry(entry.media_key)

    assert saved is not None
    assert saved.media_key == entry.media_key




# --- Completed At Persistence ---

def test_completed_at_insert_and_read(repository):
    completed_date = BASE_DATE + timedelta(days=2)

    entry = make_entry(
        status=LibraryStatus.COMPLETED,
        rating=9,
        completed_at=completed_date
    )

    repository.add_entry(entry)

    saved = repository.get_entry(entry.media_key)

    assert saved is not None
    assert saved.completed_at == completed_date
    assert isinstance(saved.completed_at, datetime)

    all_entries = repository.get_all_entries()
    assert all_entries[0].completed_at == completed_date


def test_completed_at_null(repository):
    entry = make_entry(
        status=LibraryStatus.PLANNED,
        completed_at=None
    )

    repository.add_entry(entry)

    saved = repository.get_entry(entry.media_key)

    assert saved is not None
    assert saved.completed_at is None
    assert repository.get_all_entries()[0].completed_at is None


def test_completed_at_update(repository):
    entry = make_entry()
    repository.add_entry(entry)

    completed_date = BASE_DATE + timedelta(days=3)

    updated = make_entry(
        status=LibraryStatus.COMPLETED,
        rating=9,
        notes="Finished!",
        completed_at=completed_date
    )

    assert repository.update_entry(updated) is True

    saved = repository.get_entry(entry.media_key)

    assert saved is not None
    assert saved.status == LibraryStatus.COMPLETED
    assert saved.completed_at == completed_date
    assert saved.added_at == BASE_DATE


def test_completed_at_can_be_cleared(repository):
    entry = make_entry(
        status=LibraryStatus.COMPLETED,
        rating=9,
        completed_at=BASE_DATE
    )

    repository.add_entry(entry)

    updated = make_entry(
        status=LibraryStatus.IN_PROGRESS,
        rating=None,
        completed_at=None
    )

    assert repository.update_entry(updated) is True

    saved = repository.get_entry(entry.media_key)

    assert saved is not None
    assert saved.completed_at is None
    assert saved.status == LibraryStatus.IN_PROGRESS
