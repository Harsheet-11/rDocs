from pathlib import Path
from typing import List, Dict, Optional
import logging
import sqlite3
import json

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "papers.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(
        str(DB_PATH),
        detect_types=sqlite3.PARSE_DECLTYPES
    )
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database() -> None:
    logger.info(f"Initializing database at: {DB_PATH}")

    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                filename    TEXT    NOT NULL,
                status      TEXT    DEFAULT 'uploaded',
                total_pages INTEGER DEFAULT 0,
                total_lines INTEGER DEFAULT 0,
                file_path   TEXT,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS line_map (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id     INTEGER NOT NULL,
                page         INTEGER NOT NULL,
                line_on_page INTEGER NOT NULL,
                global_line  INTEGER NOT NULL,
                text         TEXT    NOT NULL,
                FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS results (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id            INTEGER NOT NULL UNIQUE,
                claims_json         TEXT    NOT NULL DEFAULT '[]',
                implementation_json TEXT    NOT NULL DEFAULT '{}',
                total_claims        INTEGER DEFAULT 0,
                verified_claims     INTEGER DEFAULT 0,
                created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
            )
        """)

        conn.commit()

        _add_column_if_missing(cursor, conn, "papers", "file_path", "TEXT")

        _add_column_if_missing(cursor, conn, "results", "implementation_json", "TEXT NOT NULL DEFAULT '{}'")

        _add_column_if_missing(cursor, conn, "results", "total_claims", "INTEGER DEFAULT 0")

        _add_column_if_missing(cursor, conn, "results", "verified_claims", "INTEGER DEFAULT 0")

        logger.info("Database initialized successfully")


def _add_column_if_missing(cursor, conn, table, column, definition):
    cursor.execute(f"PRAGMA table_info({table})")
    existing_columns = [row[1] for row in cursor.fetchall()]

    if column not in existing_columns:
        logger.info(f"Migration: adding {table}.{column}")
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.commit()


def create_paper(filename: str, file_path: str) -> int:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO papers (filename, status, file_path) VALUES (?, ?, ?)",
            (filename, "uploaded", file_path)
        )
        conn.commit()

        paper_id = cursor.lastrowid
        if paper_id is None:
            raise RuntimeError("Failed to create paper record")

        return paper_id


def update_paper_status(paper_id: int, status: str, total_pages: Optional[int] = None, total_lines: Optional[int] = None) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()

        if total_pages is not None and total_lines is not None:
            cursor.execute(
                "UPDATE papers SET status = ?, total_pages = ?, total_lines = ? WHERE id = ?",
                (status, total_pages, total_lines, paper_id)
            )
        else:
            cursor.execute(
                "UPDATE papers SET status = ? WHERE id = ?",
                (status, paper_id)
            )

        conn.commit()


def get_paper(paper_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM papers WHERE id = ?", (paper_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def save_lines(paper_id: int, lines: List[Dict]) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.executemany(
            "INSERT INTO line_map (paper_id, page, line_on_page, global_line, text) VALUES (?, ?, ?, ?, ?)",
            [(paper_id, l["page"], l["line_on_page"], l["global_line"], l["text"]) for l in lines]
        )

        conn.commit()


def get_paper_lines(paper_id: int) -> List[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT page, line_on_page, global_line, text FROM line_map WHERE paper_id = ? ORDER BY global_line ASC",
            (paper_id,)
        )
        return [dict(r) for r in cursor.fetchall()]


def save_results(paper_id: int, claims: List[Dict], implementation: Optional[Dict] = None, total_claims: int = 0, verified_claims: int = 0) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO results (paper_id, claims_json, implementation_json, total_claims, verified_claims) VALUES (?, ?, ?, ?, ?)",
            (
                paper_id,
                json.dumps(claims, ensure_ascii=False),
                json.dumps(implementation or {}, ensure_ascii=False),
                total_claims,
                verified_claims
            )
        )
        conn.commit()


def get_paper_results(paper_id: int) -> Optional[List[Dict]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT claims_json FROM results WHERE paper_id = ?", (paper_id,))
        row = cursor.fetchone()
        return json.loads(row["claims_json"]) if row else None


def get_paper_implementation(paper_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT implementation_json FROM results WHERE paper_id = ?", (paper_id,))
        row = cursor.fetchone()

        if not row:
            return None

        raw = row["implementation_json"]

        if not raw:
            return {}

        try:
            return json.loads(raw)
        except:
            return {}