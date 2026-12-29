"""Grading rules adapted from tsu-ki/Sentiment-Analysis src/utils.py.

The original asks a language model for up to five topics, then:
- overall sentiment is the majority label, ties broken by like counts
- sentiment_score maps positive/neutral/negative to +1/0/-1, averages, times 5
- impact score is (likes + 2 * comment_count) / followers * 100

This dataset has comment labels, likes, and replies. It has no follower
counts, so the follower division is not applied and no follower number is invented.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict

SENTIMENT_MAP = {"positive": 1, "neutral": 0, "negative": -1}
SENTIMENTS = ("positive", "neutral", "negative")

# Concrete themes only. A comment can match more than one.
TOPIC_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Tutorial clarity", ("tutorial", "course", "lesson", "explained")),
    ("Product quality", ("broken", "quality", "bug", "crash")),
    ("Pricing", ("price", "pricing", "expensive", "cheap")),
    ("Performance", ("slow", "fast", "lag", "performance")),
    ("Recommendation", ("recommend", "worth")),
)


def compute_sentiment_score(topics: list[dict], overall_sentiment: str) -> float:
    """Return a score from -5 to 5. Same rule as the original helper."""
    if topics:
        vals = [
            SENTIMENT_MAP.get(str(topic.get("sentiment", "neutral")).lower(), 0)
            for topic in topics
        ]
        avg = sum(vals) / len(vals)
    else:
        avg = SENTIMENT_MAP.get(overall_sentiment.lower(), 0)
    return round(avg * 5, 2)


def engagement_numerator(like_total: int, comment_count: int) -> int:
    """Numerator of the original impact score. Followers are not in this dataset."""
    return int(like_total) + 2 * int(comment_count)


def impact_score(like_total: int, comment_count: int, followers: int | None) -> float | None:
    """Original impact score. Returns None when follower count is missing or zero."""
    if not followers:
        return None
    return round((like_total + 2 * comment_count) / followers * 100, 2)


def prompt_hash(texts: list[str]) -> str:
    """SHA-256 of the first 1000 characters of the comment list, as in the original."""
    payload = json.dumps(texts)[:1000]
    return hashlib.sha256(payload.encode()).hexdigest()


def _majority(rows: list[dict]) -> str:
    """Majority source label. Equal counts are broken by total likes."""
    counts = {label: 0 for label in SENTIMENTS}
    likes = {label: 0 for label in SENTIMENTS}
    for row in rows:
        label = row["source_sentiment"]
        counts[label] += 1
        likes[label] += int(row["like_count"])
    return max(SENTIMENTS, key=lambda label: (counts[label], likes[label]))


def _topics_for(comments: list[dict]) -> list[dict]:
    matched: dict[str, list[dict]] = defaultdict(list)
    compiled = [
        (name, re.compile(r"\b(?:" + "|".join(words) + r")\b", re.IGNORECASE))
        for name, words in TOPIC_RULES
    ]
    for comment in comments:
        text = comment["text"]
        for name, pattern in compiled:
            if pattern.search(text):
                matched[name].append(comment)
    ranked = sorted(matched.items(), key=lambda item: len(item[1]), reverse=True)[:5]
    topics = []
    for name, rows in ranked:
        topics.append(
            {
                "topic": name,
                "sentiment": _majority(rows),
                "comment_count": len(rows),
            }
        )
    return topics


def grade_video(video_id: str, title: str, comments: list[dict]) -> dict:
    """Grade one video from abstracted comments.

    Uses the 100 highest-liked comments, matching the original analyzer limit.
    """
    if not comments:
        raise ValueError(f"no comments for video {video_id}")
    ranked = sorted(comments, key=lambda row: int(row["like_count"]), reverse=True)[:100]
    overall = _majority(ranked)
    topics = _topics_for(ranked)
    like_total = sum(int(row["like_count"]) for row in ranked)
    reply_total = sum(int(row["reply_count"]) for row in ranked)
    texts = [row["text"] for row in ranked]
    return {
        "platform": "youtube",
        "post_fk": video_id,
        "permalink": f"https://www.youtube.com/watch?v={video_id}",
        "title": title,
        "topics": topics,
        "overall_sentiment": overall,
        "sentiment_score": compute_sentiment_score(topics, overall),
        "engagement_score": engagement_numerator(like_total, len(ranked)),
        "impact_score": impact_score(like_total, len(ranked), None),
        "comment_count": len(ranked),
        "like_total": like_total,
        "reply_total": reply_total,
        "grader": "dataset-label+keyword-topics",
        "prompt_hash": prompt_hash(texts),
    }
