"""Command line: python -m pipeline run | list | show VIDEO_ID"""

from __future__ import annotations

import argparse
import json
import sys

from .run import DB_PATH, run
from .store import get_result, list_results


def _print_summary(summary: dict) -> None:
    print(f"Loaded {summary['comments']} comments across {summary['videos']} videos.")
    print(f"Sample: {summary['sample_path']}")
    print(f"Database: {summary['db_path']}")
    print("Videos:")
    for video_id in summary["video_ids"]:
        print(f"  {video_id}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Comment insight pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Download a sample, grade it, store it")
    run_parser.add_argument("--max-rows", type=int, default=8000)
    run_parser.add_argument("--min-comments", type=int, default=8)
    run_parser.add_argument("--max-videos", type=int, default=12)
    run_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Download again even if data/raw/comments_sample.csv exists",
    )

    sub.add_parser("list", help="Show graded videos")
    show_parser = sub.add_parser("show", help="Show one video grade")
    show_parser.add_argument("video_id")

    args = parser.parse_args(argv)
    if args.command == "run":
        summary = run(
            max_rows=args.max_rows,
            min_comments=args.min_comments,
            max_videos=args.max_videos,
            refresh=args.refresh,
        )
        _print_summary(summary)
        return 0

    if not DB_PATH.exists():
        print("No database yet. Run: python -m pipeline run", file=sys.stderr)
        return 1

    if args.command == "list":
        for row in list_results(DB_PATH):
            print(
                f"{row['post_fk']}  {row['overall_sentiment']:8}  "
                f"sentiment {row['sentiment_score']:+5.2f}  "
                f"engagement {row['engagement_score']:5}  "
                f"n={row['comment_count']:3}  {row['title']}"
            )
        return 0

    row = get_result(DB_PATH, args.video_id)
    if row is None:
        print(f"No grade for {args.video_id}", file=sys.stderr)
        return 1
    print(row["title"])
    print(row["permalink"])
    print(
        f"overall {row['overall_sentiment']}  "
        f"sentiment_score {row['sentiment_score']}  "
        f"engagement_score {row['engagement_score']}  "
        f"impact_score {row['impact_score']}"
    )
    print(f"comments {row['comment_count']}  likes {row['like_total']}  grader {row['grader']}")
    print("topics:")
    print(json.dumps(json.loads(row["topics_json"]), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
