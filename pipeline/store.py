"""SQLite stand-in for the original Neon Postgres tables."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE video (
    video_id TEXT PRIMARY KEY,
    title TEXT,
    category_id TEXT,
    category_name TEXT
);

CREATE TABLE comment (
    comment_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    post_fk TEXT NOT NULL,
    author TEXT,
    like_count INTEGER NOT NULL,
    reply_count INTEGER NOT NULL,
    text TEXT NOT NULL,
    source_sentiment TEXT NOT NULL,
    published_at TEXT,
    country_code TEXT
);

CREATE TABLE analysis_result (
    platform TEXT NOT NULL,
    post_fk TEXT NOT NULL,
    permalink TEXT,
    title TEXT,
    topics_json TEXT NOT NULL,
    overall_sentiment TEXT NOT NULL,
    sentiment_score REAL NOT NULL,
    engagement_score INTEGER NOT NULL,
    impact_score REAL,
    comment_count INTEGER NOT NULL,
    like_total INTEGER NOT NULL,
    reply_total INTEGER NOT NULL,
    grader TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    analyzed_at TEXT NOT NULL,
    PRIMARY KEY (platform, post_fk)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def rebuild(path: Path, comments: list[dict], grades: list[dict]) -> None:
    """Replace the database so a second run shows the latest sample only."""
    if path.exists():
        path.unlink()
    analyzed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        videos = {}
        for comment in comments:
            videos[comment["post_fk"]] = (
                comment["post_fk"],
                comment["video_title"],
                comment["category_id"],
                comment["category_name"],
            )
        conn.executemany(
            "INSERT INTO video (video_id, title, category_id, category_name) VALUES (?, ?, ?, ?)",
            videos.values(),
        )
        conn.executemany(
            """
            INSERT INTO comment (
                comment_id, platform, post_fk, author, like_count, reply_count,
                text, source_sentiment, published_at, country_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["comment_id"],
                    row["platform"],
                    row["post_fk"],
                    row["author"],
                    row["like_count"],
                    row["reply_count"],
                    row["text"],
                    row["source_sentiment"],
                    row["published_at"],
                    row["country_code"],
                )
                for row in comments
            ],
        )
        conn.executemany(
            """
            INSERT INTO analysis_result (
                platform, post_fk, permalink, title, topics_json, overall_sentiment,
                sentiment_score, engagement_score, impact_score, comment_count,
                like_total, reply_total, grader, prompt_hash, analyzed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    grade["platform"],
                    grade["post_fk"],
                    grade["permalink"],
                    grade["title"],
                    json.dumps(grade["topics"]),
                    grade["overall_sentiment"],
                    grade["sentiment_score"],
                    grade["engagement_score"],
                    grade["impact_score"],
                    grade["comment_count"],
                    grade["like_total"],
                    grade["reply_total"],
                    grade["grader"],
                    grade["prompt_hash"],
                    analyzed_at,
                )
                for grade in grades
            ],
        )


def list_results(path: Path) -> list[sqlite3.Row]:
    with connect(path) as conn:
        return list(
            conn.execute(
                """
                SELECT post_fk, title, overall_sentiment, sentiment_score,
                       engagement_score, comment_count
                FROM analysis_result
                ORDER BY sentiment_score DESC, engagement_score DESC
                """
            )
        )


def get_result(path: Path, video_id: str) -> sqlite3.Row | None:
    with connect(path) as conn:
        return conn.execute(
            "SELECT * FROM analysis_result WHERE post_fk = ?",
            (video_id,),
        ).fetchone()
