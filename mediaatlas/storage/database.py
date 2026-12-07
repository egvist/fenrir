import sqlite3
from pathlib import Path

def get_connection() -> sqlite3.Connection:
    current_file = Path(__file__).resolve()
    project_root = current_file.parents[2]

    data_path = project_root / "data"
    data_path.mkdir(parents=True, exist_ok=True)

    db_path = data_path / "mediatlas.db"

    connection = sqlite3.connect(db_path)
    return connection