# Comment insight pipeline

A beginner data-engineering project. It follows the stages in [tsu-ki/Sentiment-Analysis](https://github.com/tsu-ki/Sentiment-Analysis) and replaces Apify with a public dataset.

## What the original project does

`tsu-ki/Sentiment-Analysis` is a FastAPI service. One `POST /analyze/run` starts this order:

1. **Source.** A scraper worker reads posts already stored in Postgres, then calls Apify actors (`instagram-comment-scraper` and `youtube-comments-scraper`) for the comments. YouTube runs first, then Instagram. Raw actor fields are mapped onto one comment shape (`extract_youtube_comment` accepts both old and new Apify field names).
2. **Store the raw comments.** Instagram rows go to `comment`. YouTube rows go to `youtube_comment`. Duplicates are ignored.
3. **Grade.** For each post, the analyzer takes the 100 most-liked comments and asks GPT-4o-mini for at most five concrete topics and one overall sentiment. Overall sentiment is the majority label. Ties break by like count. `sentiment_score` maps positive/neutral/negative to +1/0/−1, averages those, and multiplies by 5, so the range is −5 to 5. `score` is `(likes + 2 × comment count) / followers × 100`. A SHA-256 of the first 1000 characters of the comment list is stored with the result.
4. **Save.** One `analysis_result` row per post.

Apify is a paid scraper. This project does not call it.

## What this project does instead

The source is the public Hugging Face dataset [AmaanP314/youtube-comment-sentiment](https://huggingface.co/datasets/AmaanP314/youtube-comment-sentiment) (CC-BY-SA-4.0, about 1 million labeled YouTube comments). Labels were produced with a model plus manual checks, and some rows are synthetic rewrites made to balance the classes. The pipeline downloads a slice, not the full file.

| Stage | Original | This project |
|---|---|---|
| Source | Apify actors | CSV slice from Hugging Face |
| Abstraction | Map actor JSON onto comment columns | Map dataset columns onto the same comment idea |
| Grading | GPT-4o-mini topics and sentiment | The dataset's Positive/Neutral/Negative label, plus a small keyword topic list |
| Impact score | Divide by follower count | Followers are not in the file, so `impact_score` is empty. `engagement_score` keeps the numerator: likes + 2 × comments |
| Database | Neon Postgres | A local SQLite file, `data/insights.db` |

No API key is required.

## Run it

From this folder, with Python 3.11 or newer:

```bash
python3 -m pipeline run
python3 -m pipeline list
python3 -m pipeline show VIDEO_ID
```

`run` downloads the first 8000 CSV rows, keeps up to 12 videos that have at least 8 comments in that slice, grades them, and writes:

- `data/raw/comments_sample.csv`
- `data/insights.db`

Run again and it reuses the sample. `python3 -m pipeline run --refresh` downloads a new slice.

Check the grading rules without a download:

```bash
python3 -m unittest tests/test_pipeline.py
```

## Tables

`video` is one row per video. `comment` is one row per comment, with the source sentiment kept on the row. `analysis_result` is one grade per video: topics, overall sentiment, sentiment score, engagement score, and the prompt hash.

## Limits

The keyword topics are a teaching stand-in for the original language-model topics. They only fire when a comment contains one of a few words (`price`, `tutorial`, `broken`, and so on). A video can have an overall sentiment and an empty topic list. That matches the original fallback.

The sample is the start of the file, not a random draw of the million rows. Raise `--max-rows` for a wider slice.
