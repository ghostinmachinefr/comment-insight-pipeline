"""Run extract, then abstract, then grade, then load."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .abstract import abstract_row
from .extract import fetch_rows, read_sample, select_videos, write_sample
from .grade import grade_video
from .store import rebuild

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "data" / "raw" / "comments_sample.csv"
DB_PATH = ROOT / "data" / "insights.db"


def comments_from_rows(rows: list[dict]) -> list[dict]:
    comments = []
    seen: set[str] = set()
    for raw in rows:
        comment = abstract_row(raw)
        if comment is None or comment["comment_id"] in seen:
            continue
        seen.add(comment["comment_id"])
        comments.append(comment)
    return comments


def grade_comments(comments: list[dict]) -> list[dict]:
    by_video: dict[str, list[dict]] = defaultdict(list)
    titles: dict[str, str] = {}
    for comment in comments:
        by_video[comment["post_fk"]].append(comment)
        titles[comment["post_fk"]] = comment["video_title"]
    return [
        grade_video(video_id, titles[video_id], rows)
        for video_id, rows in by_video.items()
    ]


def run_rows(rows: list[dict], db_path: Path = DB_PATH) -> dict:
    comments = comments_from_rows(rows)
    grades = grade_comments(comments)
    rebuild(db_path, comments, grades)
    return {"comments": len(comments), "videos": len(grades), "db_path": db_path}


def run(
    max_rows: int = 8000,
    min_comments: int = 8,
    max_videos: int = 12,
    refresh: bool = False,
) -> dict:
    if refresh or not SAMPLE_PATH.exists():
        scanned = fetch_rows(max_rows)
        video_ids, kept = select_videos(scanned, min_comments, max_videos)
        if not video_ids:
            raise RuntimeError(
                f"No video in the first {max_rows} rows has {min_comments} comments. "
                "Raise --max-rows."
            )
        write_sample(SAMPLE_PATH, kept)
    else:
        kept = read_sample(SAMPLE_PATH)
        video_ids = list(dict.fromkeys(row["VideoID"] for row in kept))
    summary = run_rows(kept)
    summary["sample_path"] = SAMPLE_PATH
    summary["video_ids"] = video_ids
    return summary
