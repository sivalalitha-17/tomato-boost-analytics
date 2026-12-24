# Tomato Boost ads analysis

Does Tomato's Boost ad product create new orders, or take credit for orders restaurants would have got anyway?

**Live app:** https://tomato-boost-wi45.onrender.com (after a quiet spell, the first visit takes about a minute)

**Start here:** the [2-page executive readout](app/static/executive-readout.pdf). The running app also serves it at `/static/executive-readout.pdf`.

## Run it

Unzip the dataset into `data/raw/`, then:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build.py
```

This builds `warehouse/tomato.duckdb` and runs every test. It exits with an error if a test fails. To regenerate the answers to the 15 questions, run `.venv/bin/python answers.py`.

## Dashboards

```bash
.venv/bin/python -m uvicorn app.main:app --port 8017
```

- http://localhost:8017 is the ads team dashboard.
- http://localhost:8017/restaurant is the restaurant view. In production each restaurant would sign in and see only its own page; here you can pick any restaurant.

The app reads `serving/tomato.duckdb`, which `build.py` exports after all tests pass. `.venv/bin/python -m tests.test_app` checks the dashboards against the metric definitions.

## AI analyst

http://localhost:8017/ask answers questions in plain English with the figure, a chart and the SQL. Create a file called `.env` in this folder with your Gemini API key (create one free in [Google AI Studio](https://aistudio.google.com/api-keys)):

```
GEMINI_API_KEY=your-key
```

`POST /api/ask` with `{"question": "..."}` returns `answer`, `value` and `sql` (plus `kind`, `columns`, `rows` and `chart` for the page).

- **Semantic layer:** the model gets the metric definitions in `semantic/metrics.yml` and the data dictionary, not free rein over formulas.
- **Real figures:** `value` is read from the query result, never typed by the model. An answer with no query behind it is not returned.
- **Read-only, twice:** a SQL parser allows only a single SELECT on known tables, and the database is opened read-only with file and network access off.
- **Free-tier models:** it uses Gemini 3.5 Flash-Lite, then 3.1 Flash-Lite, then Helium when one is busy or out of quota. Answers can take over 30 seconds at busy times. Set `ANALYST_MODELS` to change them. See the [accuracy report](docs/analyst_accuracy.md).
- **Limits:** 30 questions a minute per visitor and 1,000 a day in total. Change them with `ASK_PER_MINUTE` and `ASK_PER_DAY`.

| Command | What it does |
|---|---|
| `.venv/bin/python -m tests.test_analyst` | Offline tests of the safety checks. No key needed. |
| `.venv/bin/python -m tests.eval_analyst` | Scores the analyst on 20 questions and writes `docs/analyst_accuracy.md`. Uses the API. |

## Deploy

[Deploy to Render](https://render.com/deploy?repo=https://github.com/sivalalitha-17/tomato-boost-analytics) uses `render.yaml` and the free plan, and asks for `GEMINI_API_KEY`. The free plan sleeps after 15 minutes without visitors, and the next visit takes about a minute.

The `Dockerfile` runs the dashboards and the analyst together. Set `GEMINI_API_KEY` as a secret on the host; never commit it. The app listens on `$PORT`, or 7860 if that is not set. `serving/tomato.duckdb` must be in the repo, because the app ships with it.

## Where things are

| Path | Contents |
|---|---|
| `models/` | SQL for the cleaned tables and the star schema |
| `tests/` | Unique, not-null, relationship, accepted-value and business-rule tests |
| `semantic/metrics.yml` | Metric definitions |
| `app/` | Web app: dashboards and their data API |
| `readout.py` | Rebuilds the executive readout PDF from the warehouse (needs Google Chrome) |
| `questions/` | One query per business question |
| [`docs/answers.md`](docs/answers.md) | The 15 answers with their queries |
| `incrementality.py` | Causal estimate of Boost's effect, run by `build.py` |
| [`docs/incrementality.md`](docs/incrementality.md) | Method, checks and results for incremental ROAS |
| `root_cause.py` | Week-21 analysis, run by `build.py` |
| [`docs/week21_root_cause.md`](docs/week21_root_cause.md) | What broke in Kolkata, the evidence and the cost |
| [`docs/decisions.md`](docs/decisions.md) | How the spec's ambiguities were settled |
| [`docs/data_dictionary.md`](docs/data_dictionary.md) | Every table and column |
