import tempfile
import unittest
from pathlib import Path

from pipeline.abstract import abstract_row
from pipeline.extract import select_videos
from pipeline.grade import (
    compute_sentiment_score,
    engagement_numerator,
    grade_video,
    impact_score,
)
from pipeline.run import run_rows


def comment(text: str, sentiment: str, likes: int, replies: int = 0, comment_id: str = "c") -> dict:
    return {
        "post_fk": "vid1",
        "comment_id": comment_id,
        "text": text,
        "source_sentiment": sentiment,
        "like_count": likes,
        "reply_count": replies,
        "video_title": "A video",
    }


class GradeTests(unittest.TestCase):
    def test_sentiment_score_averages_topics_then_scales(self):
        topics = [
            {"sentiment": "positive"},
            {"sentiment": "negative"},
            {"sentiment": "neutral"},
        ]
        self.assertEqual(compute_sentiment_score(topics, "positive"), 0.0)

    def test_sentiment_score_falls_back_when_there_are_no_topics(self):
        self.assertEqual(compute_sentiment_score([], "negative"), -5.0)

    def test_tie_breaks_on_likes(self):
        rows = [
            comment("ok", "positive", 0, comment_id="1"),
            comment("ok", "positive", 0, comment_id="2"),
            comment("no", "negative", 9, comment_id="3"),
            comment("no", "negative", 1, comment_id="4"),
        ]
        grade = grade_video("vid1", "A video", rows)
        self.assertEqual(grade["overall_sentiment"], "negative")
        self.assertEqual(grade["engagement_score"], engagement_numerator(10, 4))
        self.assertIsNone(grade["impact_score"])

    def test_majority_wins_even_when_the_other_side_has_more_likes(self):
        rows = [
            comment("yes", "positive", 0, comment_id="1"),
            comment("yes", "positive", 0, comment_id="2"),
            comment("yes", "positive", 0, comment_id="3"),
            comment("no", "negative", 100, comment_id="4"),
        ]
        self.assertEqual(grade_video("vid1", "A video", rows)["overall_sentiment"], "positive")

    def test_topic_comes_from_keywords(self):
        rows = [comment("The price is expensive", "negative", 2, comment_id="1")]
        topics = grade_video("vid1", "A video", rows)["topics"]
        self.assertEqual(topics[0]["topic"], "Pricing")
        self.assertEqual(topics[0]["sentiment"], "negative")

    def test_impact_score_uses_followers_when_they_exist(self):
        self.assertEqual(impact_score(10, 5, 100), 20.0)
        self.assertIsNone(impact_score(10, 5, 0))


class AbstractTests(unittest.TestCase):
    def test_maps_youtube_columns(self):
        row = abstract_row(
            {
                "CommentID": "abc",
                "VideoID": "vid",
                "VideoTitle": "Hello",
                "AuthorName": "@sam",
                "CommentText": "Nice tutorial",
                "Sentiment": "Positive",
                "Likes": "3",
                "Replies": "1",
                "PublishedAt": "2025-01-01 00:00:00",
                "CountryCode": "IN",
                "CategoryID": "27",
            }
        )
        self.assertEqual(row["platform"], "youtube")
        self.assertEqual(row["source_sentiment"], "positive")
        self.assertEqual(row["category_name"], "Education")
        self.assertEqual(row["like_count"], 3)

    def test_drops_blank_text(self):
        self.assertIsNone(
            abstract_row(
                {
                    "CommentID": "abc",
                    "VideoID": "vid",
                    "CommentText": "  ",
                    "Sentiment": "Neutral",
                }
            )
        )


class SelectTests(unittest.TestCase):
    def test_keeps_videos_with_enough_comments(self):
        rows = []
        for index in range(3):
            rows.append({"VideoID": "short"})
        for index in range(6):
            rows.append({"VideoID": "long"})
        chosen, kept = select_videos(rows, min_comments=5, max_videos=10)
        self.assertEqual(chosen, ["long"])
        self.assertEqual(len(kept), 6)


class EndToEndTests(unittest.TestCase):
    def test_run_rows_writes_sqlite(self):
        raw_rows = []
        for index, sentiment in enumerate(["Positive", "Positive", "Negative"]):
            raw_rows.append(
                {
                    "CommentID": f"c{index}",
                    "VideoID": "abc123xyz12",
                    "VideoTitle": "Spring Boot ports",
                    "AuthorName": "@a",
                    "CommentText": "The price of the course is fine" if index == 2 else "Clear lesson",
                    "Sentiment": sentiment,
                    "Likes": "1",
                    "Replies": "0",
                    "PublishedAt": "2024-01-01 00:00:00",
                    "CountryCode": "US",
                    "CategoryID": "27",
                }
            )
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "insights.db"
            summary = run_rows(raw_rows, db_path)
            self.assertEqual(summary["videos"], 1)
            self.assertEqual(summary["comments"], 3)
            self.assertTrue(db_path.exists())


if __name__ == "__main__":
    unittest.main()
