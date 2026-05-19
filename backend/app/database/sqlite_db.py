from pathlib import Path
from typing import List, Dict, Optional, Any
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
        
        # Papers table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                filename    TEXT    NOT NULL,
                status      TEXT    DEFAULT 'uploaded',
                total_pages INTEGER DEFAULT 0,
                total_lines INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Line map table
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
        
        # Results table — Phase 3 schema
        # ONE definition only. No duplicates.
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
        
        # Migration safety net
        # Runs every startup. Safe to run on already-correct databases.
        # Fixes databases created with old schema automatically.
        _add_column_if_missing(
            cursor, conn,
            table="results",
            column="implementation_json",
            definition="TEXT NOT NULL DEFAULT '{}'"
        )
        _add_column_if_missing(
            cursor, conn,
            table="results",
            column="total_claims",
            definition="INTEGER DEFAULT 0"
        )
        _add_column_if_missing(
            cursor, conn,
            table="results",
            column="verified_claims",
            definition="INTEGER DEFAULT 0"
        )
        
        logger.info("Database initialized successfully")


def _add_column_if_missing(
    cursor: sqlite3.Cursor,
    conn: sqlite3.Connection,
    table: str,
    column: str,
    definition: str
) -> None:
    """
    Safely adds a column to a table only if it does not already exist.
    
    WHY THIS EXISTS:
    SQLite does not support ALTER TABLE ADD COLUMN IF NOT EXISTS.
    We check manually using PRAGMA table_info.
    Safe to call multiple times — does nothing if column exists.
    
    WHAT IT FIXES:
    Databases created before Phase 3 are missing implementation_json,
    total_claims, verified_claims columns.
    This adds them automatically on startup.
    No manual migration needed.
    """
    cursor.execute(f"PRAGMA table_info({table})")
    existing_columns = [row[1] for row in cursor.fetchall()]
    
    if column not in existing_columns:
        logger.info(f"Migration: adding missing column {table}.{column}")
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.commit()
    # If column exists: do nothing, no log needed


def create_paper(filename: str) -> int:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO papers (filename, status) VALUES (?, ?)",
            (filename, "uploaded")
        )
        conn.commit()
        paper_id = cursor.lastrowid
        if paper_id is None:
            raise RuntimeError("Failed to create paper record")
        logger.info(f"Created paper record: id={paper_id}, filename={filename}")
        return paper_id


def update_paper_status(
    paper_id: int,
    status: str,
    total_pages: Optional[int] = None,
    total_lines: Optional[int] = None
) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        if total_pages is not None and total_lines is not None:
            cursor.execute(
                """UPDATE papers 
                   SET status = ?, total_pages = ?, total_lines = ? 
                   WHERE id = ?""",
                (status, total_pages, total_lines, paper_id)
            )
        else:
            cursor.execute(
                "UPDATE papers SET status = ? WHERE id = ?",
                (status, paper_id)
            )
        conn.commit()
        logger.info(f"Updated paper {paper_id} status to: {status}")


def get_paper(paper_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM papers WHERE id = ?",
            (paper_id,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return dict(row)


def save_lines(paper_id: int, lines: List[Dict]) -> None:
    line_tuples = [
        (
            paper_id,
            line["page"],
            line["line_on_page"],
            line["global_line"],
            line["text"]
        )
        for line in lines
    ]
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.executemany(
            """INSERT INTO line_map 
               (paper_id, page, line_on_page, global_line, text) 
               VALUES (?, ?, ?, ?, ?)""",
            line_tuples
        )
        conn.commit()
        logger.info(f"Saved {len(lines)} lines for paper {paper_id}")


def get_paper_lines(paper_id: int) -> List[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT page, line_on_page, global_line, text 
               FROM line_map 
               WHERE paper_id = ? 
               ORDER BY global_line ASC""",
            (paper_id,)
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def save_results(
    paper_id: int,
    claims: List[Dict],
    implementation: Optional[Dict] = None,
    total_claims: int = 0,
    verified_claims: int = 0
) -> None:
    claims_json         = json.dumps(claims, ensure_ascii=False)
    implementation_json = json.dumps(implementation or {}, ensure_ascii=False)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO results 
               (paper_id, claims_json, implementation_json, 
                total_claims, verified_claims) 
               VALUES (?, ?, ?, ?, ?)""",
            (paper_id, claims_json, implementation_json,
             total_claims, verified_claims)
        )
        conn.commit()
    
    logger.info(
        f"Saved {len(claims)} claims + implementation for paper {paper_id}"
    )


def get_paper_results(paper_id: int) -> Optional[List[Dict]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT claims_json FROM results WHERE paper_id = ?",
            (paper_id,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return json.loads(row["claims_json"])


def get_paper_implementation(paper_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT implementation_json FROM results WHERE paper_id = ?",
            (paper_id,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        
        raw = row["implementation_json"]
        if not raw:
            return {}
        
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {}