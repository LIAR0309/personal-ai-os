"""SQLite FTS5 index with provenance-preserving search results."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .storage import DataStore


@dataclass(frozen=True, slots=True)
class SearchResult:
    doc_id: str
    kind: str
    title: str
    content: str
    sensitivity: str
    source_ids: tuple[str, ...]
    rank: float


class SearchIndex:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS documents (
                    rowid INTEGER PRIMARY KEY,
                    doc_id TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sensitivity TEXT NOT NULL,
                    source_ids TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
                    title, content, content='documents', content_rowid='rowid', tokenize='unicode61'
                );
                CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
                    INSERT INTO documents_fts(rowid, title, content) VALUES (new.rowid, new.title, new.content);
                END;
                CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
                    INSERT INTO documents_fts(documents_fts, rowid, title, content)
                    VALUES ('delete', old.rowid, old.title, old.content);
                END;
                CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
                    INSERT INTO documents_fts(documents_fts, rowid, title, content)
                    VALUES ('delete', old.rowid, old.title, old.content);
                    INSERT INTO documents_fts(rowid, title, content) VALUES (new.rowid, new.title, new.content);
                END;
                """
            )

    def rebuild(self, store: DataStore) -> int:
        self.initialize()
        documents: list[tuple[str, str, str, str, str, str]] = []
        for event in store.iter_raw():
            documents.append(
                (
                    event.id,
                    "raw",
                    f"{event.source} / {event.conversation_id}",
                    event.content,
                    event.sensitivity,
                    event.id,
                )
            )
        for record in store.iter_derived():
            details = "\n".join(
                [record.summary]
                + [f"Fact: {item}" for item in record.facts]
                + [f"Decision: {item}" for item in record.decisions]
                + [f"Correction: {item}" for item in record.corrections]
                + [f"Preference: {item}" for item in record.preferences]
                + [
                    f"Claim ({claim['category']}, {claim['provenance']}, {claim['state']}): {claim['text']}"
                    for claim in record.claims
                ]
            )
            documents.append(
                (
                    record.id,
                    "derived",
                    f"Summary / {record.conversation_id}",
                    details,
                    record.sensitivity,
                    ",".join(record.raw_event_ids),
                )
            )
        with self._connect() as connection:
            connection.execute("DELETE FROM documents")
            connection.executemany(
                "INSERT INTO documents(doc_id,kind,title,content,sensitivity,source_ids) VALUES(?,?,?,?,?,?)",
                documents,
            )
        return len(documents)

    @staticmethod
    def _fts_query(query: str) -> str:
        tokens = re.findall(r"[\w\-]+", query, flags=re.UNICODE)
        return " OR ".join(f'"{token.replace(chr(34), "")}"' for token in tokens)

    def search(
        self,
        query: str,
        *,
        limit: int = 10,
        allowed_sensitivity: tuple[str, ...] = ("public", "private"),
    ) -> list[SearchResult]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        if not allowed_sensitivity:
            raise ValueError("allowed_sensitivity cannot be empty")
        self.initialize()
        fts_query = self._fts_query(query)
        if not fts_query:
            return []
        placeholders = ",".join("?" for _ in allowed_sensitivity)
        sql = f"""
            SELECT d.doc_id,d.kind,d.title,d.content,d.sensitivity,d.source_ids,
                   bm25(documents_fts) AS rank
            FROM documents_fts
            JOIN documents d ON d.rowid=documents_fts.rowid
            WHERE documents_fts MATCH ? AND d.sensitivity IN ({placeholders})
            ORDER BY rank LIMIT ?
        """
        with self._connect() as connection:
            rows = connection.execute(
                sql, (fts_query, *allowed_sensitivity, limit)
            ).fetchall()
        return [
            SearchResult(
                doc_id=row["doc_id"],
                kind=row["kind"],
                title=row["title"],
                content=row["content"],
                sensitivity=row["sensitivity"],
                source_ids=tuple(item for item in row["source_ids"].split(",") if item),
                rank=float(row["rank"]),
            )
            for row in rows
        ]
