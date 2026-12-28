
from mediaatlas.storage.database import get_connection
from mediaatlas.domain.models import PlayOrderEntry
from mediaatlas.domain.enums import MediaType


class PlayOrderRepository:

    def get_all_entries(self) -> list[PlayOrderEntry]:

        conn = get_connection()

        try:
            query = """
                SELECT source, media_type, external_id, position
                FROM play_order
                ORDER BY position ASC;    
            """
            rows = conn.execute(query).fetchall()

            play_order_list = []
            for row in rows:
                source, media_type, external_id, position = row
                entry = PlayOrderEntry(media_key=(source, MediaType(media_type), external_id), position=position)
                play_order_list.append(entry)

            return play_order_list

            

        finally:
            conn.close()


    def add_entry(self, media_key: tuple[str, MediaType, str]) -> bool:

        if not isinstance(media_key, tuple) or len(media_key) != 3:
            raise ValueError("Invalid media_key")

        source, media_type, external_id = media_key

        if media_type != MediaType.GAME:
            raise ValueError("media_type is not GAME")

        if not isinstance(source, str) or not source.strip():
            raise ValueError("Invalid source")

        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("Invalid external_id")

        conn = get_connection()

        try:

            conn.execute("BEGIN IMMEDIATE")

            
            query = """
                SELECT 1
                FROM library_entries
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """

            row = conn.execute(query, (source, media_type.value, external_id)).fetchone()

            if row is None:
                conn.rollback()
                return False

            play_order_query = """
                SELECT 1
                FROM play_order
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """

            row = conn.execute(play_order_query, (source, media_type.value, external_id)).fetchone()

            if row is not None:
                conn.rollback()
                return False

            last_pos_query = """
                SELECT COALESCE(MAX(position), -1) +1
                FROM play_order;
            """

            pos = conn.execute(last_pos_query).fetchone()[0]

            insert_game = """
                INSERT INTO play_order (
                    source,
                    media_type,
                    external_id,
                    position
                )
                VALUES (?,?,?,?);
            """
            conn.execute(insert_game, (source, media_type.value, external_id, pos))

            conn.commit()
            return True

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    def remove_entry(self,media_key: tuple[str, MediaType, str]) -> bool:


        if not isinstance(media_key, tuple) or len(media_key) != 3:
            raise ValueError("Invalid media_key")

        source, media_type, external_id = media_key

        if media_type != MediaType.GAME:
            raise ValueError("Invalid media_type which is not GAME")

        if not isinstance(source, str) or not source.strip():
            raise ValueError("Invalid source")

        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("Invalid external_id")


        conn = get_connection()

        try:
            conn.execute("BEGIN IMMEDIATE")

            query = """
                SELECT position
                FROM play_order
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """

            row = conn.execute(query, (source, media_type.value, external_id)).fetchone()

            if row is None:
                conn.rollback()
                return False

            pos = row[0]

            query = """
                DELETE FROM play_order
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """
            cursor = conn.execute(query, (source, media_type.value, external_id))

            if cursor.rowcount == 0:
                conn.rollback()
                return False
            

            query = """
                UPDATE play_order
                SET position = position - 1
                WHERE position > ?;
            """

            conn.execute(query, (pos,))
            
            conn.commit()
            return True
            

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()


    def move_up(self, media_key: tuple[str, MediaType, str]) -> bool:

        if not isinstance(media_key, tuple) or len(media_key) != 3:
            raise ValueError("Invalid media_key")

        source, media_type, external_id = media_key

        if media_type != MediaType.GAME:
            raise ValueError("Invalid media_type which is not GAME")

        if not isinstance(source, str) or not source.strip():
            raise ValueError("Invalid source")

        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("Invalid external_id")


        conn = get_connection()

        try:
            conn.execute("BEGIN IMMEDIATE")

            query = """
                SELECT position
                FROM play_order
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """

            row = conn.execute(query, (source, media_type.value, external_id)).fetchone()

            if row is None or row[0] == 0:
                conn.rollback()
                return False

            pos = row[0]

            target_position = pos - 1

            query = """
                SELECT 1
                FROM play_order
                WHERE position = ?;
            """

            row = conn.execute(query, (target_position,)).fetchone()

            if row is None:
                conn.rollback()
                return False

            query = """
                UPDATE play_order
                SET position = CASE
                    WHEN position = ? THEN ?
                    WHEN position = ? THEN ?
                    ELSE position
                END
                WHERE position IN (?, ?);
            """
            conn.execute(query, (pos, target_position, target_position, pos, pos, target_position))


            conn.commit()
            return True
        
        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()



    def move_down(self, media_key: tuple[str, MediaType, str]) -> bool:

        if not isinstance(media_key, tuple) or len(media_key) != 3:
            raise ValueError("Invalid media_key")

        source, media_type, external_id = media_key

        if media_type != MediaType.GAME:
            raise ValueError("Invalid media_type which is not GAME")

        if not isinstance(source, str) or not source.strip():
            raise ValueError("Invalid source")

        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("Invalid external_id")

        conn = get_connection()

        try:
            conn.execute("BEGIN IMMEDIATE")

            query = """
                SELECT position
                FROM play_order
                WHERE source = ? AND media_type = ? AND external_id = ?;
            """

            row = conn.execute(query, (source, media_type.value, external_id)).fetchone()

            if row is None:
                conn.rollback()
                return False

            pos = row[0]

            target_position = pos + 1

            query = """
                SELECT 1
                FROM play_order
                WHERE position = ?;
            """

            row = conn.execute(query, (target_position,)).fetchone()

            if row is None:
                conn.rollback()
                return False

            query = """
                UPDATE play_order
                SET position = CASE
                    WHEN position = ? THEN ?
                    WHEN position = ? THEN ?
                    ELSE position
                END
                WHERE position IN (?, ?);
            """
            conn.execute(query, (pos, target_position, target_position, pos, pos, target_position))


            conn.commit()
            return True

            pass

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()
