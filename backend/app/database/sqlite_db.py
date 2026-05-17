from pathlib import Path
from typing import List, Dict, Optional, Any
import logging
import sqlite3
import json

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "papers.db"

# Connection to the SQLite database file
def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(
        str(DB_PATH),
        detect_types=sqlite3.PARSE_DECLTYPES
    )
    
    conn.row_factory = sqlite3.Row
    return conn

# Creates the database file and all tables if they do not exist
def initialize_database() -> None:
    logger.info(f"Initializing database at: {DB_PATH}")
    with get_connection() as conn:      #"with" statement ensures connection is closed when block ends
        cursor = conn.cursor()
        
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
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id    INTEGER NOT NULL UNIQUE,
                claims_json TEXT    NOT NULL,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
            )
        """)
        
        conn.commit()
        
        logger.info("Database initialized successfully")


# Inserts a new paper record into the papers table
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


# Updates the status field of a paper record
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
            # Update status only
            cursor.execute(
                "UPDATE papers SET status = ? WHERE id = ?",
                (status, paper_id)
            )
            
        conn.commit()
        
        logger.info(f"Updated paper {paper_id} status to: {status}")


# Fetches a single paper record by its id
def get_paper(paper_id: int) -> Optional[Dict]:
    
     with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT * FROM papers WHERE id = ?",
            (paper_id,)
        )
        
        row = cursor.fetchone()    
        # fetchone() = get the first (and hopefully only) result
        # Returns None if no row found
        
        if row is None:
            return None
        
        return dict(row)


# Saves ALL the text lines from a parsed PDF into the line_map table
def save_lines(paper_id: int, lines: List[Dict]) -> None:
    
    line_tuples = []
    for line in lines:
        line_tuples.append(
            (
                paper_id,
                line["page"],
                line["line_on_page"],
                line["global_line"],
                line["text"]
            )
        )
    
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


# Loads all lines for a specific paper from the database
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
        # fetchall() = get ALL matching rows (not just the first one)
        
        # Convert each sqlite3.Row to a regular dict
        return [dict(row) for row in rows]


# Saves the AI analysis results (claims list) to the results table
def save_results(paper_id: int, claims: List[Dict]) -> None:
    
    claims_json = json.dumps(claims, ensure_ascii=False)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute(
            """INSERT OR REPLACE INTO results (paper_id, claims_json) 
               VALUES (?, ?)""",
            (paper_id, claims_json)
        )
        
        conn.commit()
        
        logger.info(f"Saved {len(claims)} claims for paper {paper_id}")

# Loads the analysis results for a paper
def get_paper_results(paper_id: int) -> Optional[List[Dict]]:
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT claims_json FROM results WHERE paper_id = ?",
            (paper_id,)
        )
        
        row = cursor.fetchone()
        
        if row is None:
            return None  # paper has not been analyzed yet
        
        # Convert JSON string back to Python list
        claims = json.loads(row["claims_json"])
        return claims