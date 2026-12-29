"""Download a small slice of a public comment dataset.

Source: Amaan Poonawala, YouTube Comment Sentiment Dataset, Hugging Face.
License: CC-BY-SA-4.0.
https://huggingface.co/datasets/AmaanP314/youtube-comment-sentiment

The full file is about 1 million rows. A beginner run keeps the first
`max_rows` and then the videos that have enough comments in that slice.
"""

from __future__ import annotations

import csv
import subprocess
from collections import defaultdict
from pathlib import Path

SOURCE_URL = (
    "https://huggingface.co/datasets/AmaanP314/youtube-comment-sentiment"
    "/resolve/main/youtube-comments-sentiment.csv"
)
SOURCE_NAME = "AmaanP314/youtube-comment-sentiment"
SOURCE_LICENSE = "CC-BY-SA-4.0"

COLUMNS = [
    "CommentID",
    "VideoID",
    "VideoTitle",
    "AuthorName",
    "AuthorChannelID",
    "CommentText",
    "Sentiment",
    "Likes",
    "Replies",
    "PublishedAt",
    "CountryCode",
    "CategoryID",
]


def fetch_rows(max_rows: int) -> list[dict]:
    """Stream the CSV and stop after max_rows. Does not save the full file."""
    proc = subprocess.Popen(
        ["curl", "-fsSL", "-A", "comment-insight-pipeline", SOURCE_URL],
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert proc.stdout is not None
    rows: list[dict] = []
    try:
        reader = csv.DictReader(proc.stdout)
        for row in reader:
            rows.append(row)
            if len(rows) >= max_rows:
                break
    finally:
        proc.kill()
        proc.wait()
    if not rows:
        raise RuntimeError(f"No rows downloaded from {SOURCE_URL}")
    return rows


def select_videos(
    rows: list[dict], min_comments: int, max_videos: int
) -> tuple[list[str], list[dict]]:
    """Keep videos that have at least min_comments inside this slice."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    order: list[str] = []
    for row in rows:
        video_id = (row.get("VideoID") or "").strip()
        if not video_id:
            continue
        if video_id not in grouped:
            order.append(video_id)
        grouped[video_id].append(row)
    chosen = [video_id for video_id in order if len(grouped[video_id]) >= min_comments]
    chosen = chosen[:max_videos]
    kept = [row for video_id in chosen for row in grouped[video_id]]
    return chosen, kept


def write_sample(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_sample(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))
