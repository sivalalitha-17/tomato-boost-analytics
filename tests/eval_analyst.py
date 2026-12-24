"""Ask the real analyst the 20 test questions and write docs/analyst_accuracy.md. Uses your Gemini quota.

Runs 2 questions at a time to stay inside the free limits; set EVAL_WORKERS to change that.

    .venv/bin/python -m tests.eval_analyst                      in-process
    .venv/bin/python -m tests.eval_analyst https://my-app.com   against a deployed app
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from app import analyst, db

HERE = Path(__file__).resolve().parent
QUESTIONS = yaml.safe_load((HERE / "analyst_questions.yml").read_text())
URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else None


def ask(q):
    if not URL:
        return analyst.answer(q)
    req = urllib.request.Request(URL + "/api/ask", json.dumps({"question": q}).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.load(e)


def gold(sql):
    return db.plain(db.con.cursor().execute(sql).fetchone()[0])


def matches(got, want):
    if got is None:
        return False
    if isinstance(want, str):
        return want.lower() in str(got).lower()
    try:
        got = float(got)
    except (TypeError, ValueError):
        return False
    # Within 0.5%. Ratios may come back as fractions or percentages.
    return any(abs(g - want) <= 0.005 * abs(want) for g in (got, got / 100))


def run(item):
    t = time.time()
    r = ask(item["q"])
    want_kind = item.get("expect", "answer")
    want = [gold(item[k]) for k in ("gold", "also") if k in item]
    ok = r["kind"] == want_kind and (not want or any(matches(r["value"], w) for w in want))
    print("ok   " if ok else "WRONG", f"{time.time() - t:4.0f}s", r.get("model"), item["q"], flush=True)
    return {**item, "ok": ok, "want": want[0] if want else want_kind, "got": r, "secs": time.time() - t}


def cell(v):
    v = f"{v:,.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
    return v.replace("|", "\\|").replace("\n", " ")


def main():
    with ThreadPoolExecutor(int(os.environ.get("EVAL_WORKERS", 2))) as pool:
        res = list(pool.map(run, QUESTIONS))
    if all(r["got"]["kind"] == "error" for r in res):
        sys.exit("Every question failed, so nothing was written: " + res[0]["got"]["answer"])
    good, secs = sum(r["ok"] for r in res), sorted(r["secs"] for r in res)
    models = " and ".join(f"`{m}`" for m in sorted({r["got"].get("model", "no model") for r in res}))
    lines = ["# AI analyst accuracy", "",
             f"**{good} of {len(res)} correct** on the questions in [`analyst_questions.yml`](../tests/analyst_questions.yml), "
             f"run on {time.strftime('%d %B %Y')} with {models} at the {analyst.THINKING} thinking level. "
             f"Half the answers took under {secs[len(secs) // 2]:.0f} seconds; the slowest took {secs[-1]:.0f}.", "",
             "A number is correct if it is within 0.5% of a value from hand-written SQL. The other questions check that the analyst "
             "asks when a question is unclear and refuses what it should.", "",
             "These questions were also used to improve the analyst, so expect a somewhat lower score on new ones.", "",
             "| # | Question | Expected | Got | Correct |", "|---|---|---|---|---|"]
    for i, r in enumerate(res, 1):
        got = r["got"]["value"] if r["got"]["kind"] == "answer" else r["got"]["kind"]
        lines.append(f"| {i} | {cell(r['q'])} | {cell(r['want'])} | {cell(got)} | {'Yes' if r['ok'] else '**No**'} |")
        if not r["ok"]:
            print(f"WRONG {r['q']}\n  want {r['want']}, got {got}\n  {r['got']['answer']}\n  {r['got']['sql']}")
    (HERE.parent / "docs" / "analyst_accuracy.md").write_text("\n".join(lines) + "\n")
    print(f"{good}/{len(res)} correct, slowest {secs[-1]:.0f}s")


if __name__ == "__main__":
    main()
