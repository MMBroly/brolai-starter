from contextlib import contextmanager
from decimal import Decimal
import sqlite3

from result_parser import Result


_SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads (
    id INTEGER PRIMARY KEY,
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    board TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now'))
);
CREATE TABLE IF NOT EXISTS scores (
    upload_id INTEGER NOT NULL REFERENCES uploads(id) ON DELETE CASCADE,
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    score TEXT NOT NULL COLLATE SCORE_VALUE,
    PRIMARY KEY (upload_id, name_key)
);
CREATE INDEX IF NOT EXISTS uploads_board ON uploads(guild_id, board);
CREATE INDEX IF NOT EXISTS uploads_member ON uploads(guild_id, user_id, id);
"""

_BOARD = """
WITH candidates AS (
    SELECT name, score, name_key, MAX(created_at) OVER () AS updated_at,
           ROW_NUMBER() OVER (
               PARTITION BY name_key ORDER BY score DESC, uploads.id DESC
           ) AS name_row
    FROM uploads JOIN scores ON uploads.id = scores.upload_id
    WHERE guild_id = ? AND board = ?
)
SELECT RANK() OVER (ORDER BY score DESC), name, score, updated_at
FROM candidates
WHERE name_row = 1
ORDER BY score DESC, name_key
LIMIT ?
"""


def _compare_scores(left: str, right: str) -> int:
    first, second = Decimal(left), Decimal(right)
    return (first > second) - (first < second)


class Storage:
    def __init__(self, path: str) -> None:
        self.path = path

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path)
        try:
            connection.create_collation("SCORE_VALUE", _compare_scores)
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(_SCHEMA)
            with connection:
                yield connection
        finally:
            connection.close()

    def save(self, guild_id: int, user_id: int, board: str, rows: list[Result]) -> None:
        with self._connect() as connection:
            upload = connection.execute(
                "INSERT INTO uploads(guild_id, user_id, board) VALUES (?, ?, ?)",
                (guild_id, user_id, board),
            )
            connection.executemany(
                "INSERT INTO scores(upload_id, name_key, name, score) VALUES (?, ?, ?, ?)",
                ((upload.lastrowid, row.key, row.name, str(row.score)) for row in rows),
            )

    def show(self, guild_id: int, board: str, limit: int) -> list[tuple[int, str, str, str]]:
        with self._connect() as connection:
            return connection.execute(_BOARD, (guild_id, board, limit)).fetchall()

    def undo(self, guild_id: int, user_id: int) -> str | None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            upload = connection.execute(
                "SELECT id, board FROM uploads WHERE guild_id = ? AND user_id = ? "
                "ORDER BY id DESC LIMIT 1",
                (guild_id, user_id),
            ).fetchone()
            if upload is None:
                return None
            upload_id, board = upload
            connection.execute("DELETE FROM uploads WHERE id = ?", (upload_id,))
            return board

    def clear(self, guild_id: int, board: str) -> bool:
        with self._connect() as connection:
            deleted = connection.execute(
                "DELETE FROM uploads WHERE guild_id = ? AND board = ?", (guild_id, board)
            )
            return deleted.rowcount > 0
