"""Turn one source CSV row into the comment record the rest of the pipeline uses.

This is the abstraction step. The original project did the same job in
extract_youtube_comment(), mapping several Apify field names onto one tuple.
"""

from __future__ import annotations

REQUIRED = (
    "CommentID",
    "VideoID",
    "VideoTitle",
    "CommentText",
    "Sentiment",
    "Likes",
    "Replies",
)

YOUTUBE_CATEGORIES = {
    "1": "Film & Animation",
    "2": "Autos & Vehicles",
    "10": "Music",
    "15": "Pets & Animals",
    "17": "Sports",
    "19": "Travel & Events",
    "20": "Gaming",
    "22": "People & Blogs",
    "23": "Comedy",
    "24": "Entertainment",
    "25": "News & Politics",
    "26": "Howto & Style",
    "27": "Education",
    "28": "Science & Technology",
}


def _int(value: str | None) -> int:
    try:
        return int(value or 0)
    except ValueError:
        return 0


def abstract_row(raw: dict) -> dict | None:
    """Return one comment dict, or None when the row cannot be graded."""
    if any(not str(raw.get(key) or "").strip() for key in ("CommentID", "VideoID", "CommentText")):
        return None
    sentiment = str(raw.get("Sentiment") or "").strip().lower()
    if sentiment not in {"positive", "neutral", "negative"}:
        return None
    category_id = str(raw.get("CategoryID") or "").strip()
    return {
        "platform": "youtube",
        "post_fk": raw["VideoID"].strip(),
        "comment_id": raw["CommentID"].strip(),
        "author": (raw.get("AuthorName") or "").strip() or None,
        "like_count": _int(raw.get("Likes")),
        "reply_count": _int(raw.get("Replies")),
        "text": raw["CommentText"].strip(),
        "source_sentiment": sentiment,
        "published_at": (raw.get("PublishedAt") or "").strip() or None,
        "country_code": (raw.get("CountryCode") or "").strip() or None,
        "video_title": (raw.get("VideoTitle") or "").strip() or raw["VideoID"].strip(),
        "category_id": category_id or None,
        "category_name": YOUTUBE_CATEGORIES.get(category_id),
    }
