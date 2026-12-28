from datetime import datetime

from mediaatlas.domain.enums import LibraryStatus, MediaType
from mediaatlas.domain.models import LibraryEntry
from mediaatlas.storage.database import get_connection
import sqlite3

class LibraryRepository:

    def add_entry(self, entry: LibraryEntry) -> None:
        source, media_type, external_id = entry.media_key
        query = """
        INSERT INTO library_entries (
            source,
            external_id,
            media_type,
            status,
            rating,
            notes,
            added_at,
            completed_at,
            title,
            cover_url
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        completed_at = (entry.completed_at.isoformat()
                        if entry.completed_at is not None
                        else None)
        parameters = (source, external_id, media_type.value, entry.status.value, entry.rating, entry.notes, entry.added_at.isoformat(), completed_at, entry.title, entry.cover_url)
        conn = get_connection()
        try:
            conn.execute(query, parameters)
            conn.commit()
        finally:
            conn.close()

    def get_all_entries(self) -> list[LibraryEntry]:
        conn = get_connection()
        query = """
        SELECT
            source,
            external_id,
            media_type,
            status,
            rating,
            notes,
            added_at,
            completed_at,
            title,
            cover_url
        FROM library_entries
        ORDER BY added_at DESC, id DESC;
        """
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query).fetchall()
            library_entries = []

            for row in rows:
                entry = self._row_to_entry(row)
                library_entries.append(entry)

            return library_entries
        
        finally:
            conn.close()


    def get_entry(self, media_key: tuple[str, MediaType, str]) -> LibraryEntry | None:
        query = """
        SELECT
            source,
            external_id,
            media_type,
            status,
            rating,
            notes,
            added_at,
            completed_at,
            title,
            cover_url
        FROM library_entries
        WHERE source = ?
        AND external_id = ?
        AND media_type = ?;
        """
        source, media_type, external_id = media_key
        parameters = (source, external_id, media_type.value)
        conn = get_connection()
        try:
            
            conn.row_factory = sqlite3.Row

            row = conn.execute(query, parameters).fetchone()
            if row is None:
                return None
            
            return self._row_to_entry(row)
        finally:
            conn.close()

    def _row_to_entry(self, row: sqlite3.Row) -> LibraryEntry:
        source = row["source"]
        external_id = str(row["external_id"])
        media_type = MediaType(row["media_type"])
        status = LibraryStatus(row["status"])
        rating = row["rating"]
        notes = row["notes"]
        added_at = datetime.fromisoformat(row["added_at"])
        media_key = (source, media_type, external_id)
        completed_at = (datetime.fromisoformat(row["completed_at"])
                        if row["completed_at"] is not None
                        else None)
        title = row["title"]
        cover_url = row["cover_url"]

        lib_entry = LibraryEntry(
            media_key=media_key,
            status=status,
            rating=rating,
            notes=notes,
            added_at=added_at,
            completed_at=completed_at,
            title=title,
            cover_url=cover_url
        )
        return lib_entry


    def remove_entry(self, media_key: tuple[str, MediaType, str]) -> bool:

        if not isinstance(media_key, tuple) or len(media_key) != 3:
            raise ValueError("Invalid media_key")

        source, media_type, external_id = media_key

        if media_type != MediaType.GAME:
            raise ValueError("Invalid media_type which is not GAME")

        if not isinstance(source, str) or not source.strip():
            raise ValueError("Invalid source")

        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("Invalid external_id")

        parameters = (source, media_type.value, external_id)

        conn = get_connection()

        try:
            conn.execute("BEGIN IMMEDIATE")

            # Check whether the game exists in Play Order.
            query = """
                SELECT position
                FROM play_order
                WHERE source = ?
                AND media_type = ?
                AND external_id = ?;
            """

            row = conn.execute(query, parameters).fetchone()

            # Delete the Library entry.
            query = """
                DELETE FROM library_entries
                WHERE source = ?
                AND media_type = ?
                AND external_id = ?;
            """

            cursor = conn.execute(query, parameters)

            if cursor.rowcount == 0:
                conn.rollback()
                return False

            # Delete from Play Order only if present.
            if row is not None:

                removed_position = row[0]

                query = """
                    DELETE FROM play_order
                    WHERE source = ?
                    AND media_type = ?
                    AND external_id = ?;
                """

                conn.execute(query, parameters)

                # 4. Shift remaining positions.
                query = """
                    UPDATE play_order
                    SET position = position - 1
                    WHERE position > ?;
                """

                conn.execute(query, (removed_position,))

            conn.commit()
            return True

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()


    def update_entry(self, entry: LibraryEntry) -> bool:
        query = """
            UPDATE library_entries
            SET status = ?,
                rating = ?,
                notes = ?,
                completed_at = ?,
                title = ?,
                cover_url = ?
            WHERE source = ?
                AND external_id = ?
                AND media_type = ?;
        """        
        source, media_type, external_id = entry.media_key
        completed_at = (entry.completed_at.isoformat()
                        if entry.completed_at is not None
                        else None)
        parameters = (
            entry.status.value,
            entry.rating,
            entry.notes,
            completed_at,
            entry.title,
            entry.cover_url,
            source,
            external_id,
            media_type.value
        )
        conn = get_connection()
        try:
            cursor = conn.execute(query, parameters)
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

