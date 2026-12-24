"""Asks every question in evals/questions.json and scores the answers.

    python -m src.demand.ask.evaluate --model rules            # write the replies
    python -m src.demand.ask.evaluate --model ollama
    python -m src.demand.ask.evaluate --score                  # compare every saved reply with the right answer

Replies are saved first and scored later, so a model can run on a computer that does not have the database.
An answer is right when it returns the same rows as the reference query, or declines when it should.
"""
import argparse
import json
import re
import time

import pandas as pd

from ..config import DB_PATH, OUT_DIR, ROOT
from .layer import answer
from .planner import Claude, Ollama, Rules, plan

QUESTIONS = ROOT / "evals" / "questions.json"


def questions():
    for part, qs in json.loads(QUESTIONS.read_text()).items():
        for q, ref in qs:
            yield part, q, {"can_answer": False} if ref is None else {"can_answer": True, **ref}


def ask_all(client):
    rows = []
    for part, q, _ in questions():
        t = time.time()
        try:
            r = plan(client, q)
        except Exception as e:                                  # a failed call is a wrong answer, not a crash
            r = {"form": None, "attempts": 0, "problems": [repr(e)[:200]], "replies": []}
        rows.append({"part": part, "question": q, "form": json.dumps(r["form"]), "attempts": r["attempts"], "problems": "; ".join(r["problems"]),
                     "seconds": round(time.time() - t, 1), "replies": json.dumps(r["replies"])})
        print(part, "|", q, "|", rows[-1]["form"], flush=True)
    tag = re.sub(r"[^a-z0-9]+", "_", client.name.lower()).strip("_")
    OUT_DIR.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT_DIR / f"ask_{tag}.csv", index=False)


def read_replies(f):
    return pd.read_csv(f, keep_default_na=False)                # "null" is a reply with no valid form, not a missing value


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    return len(a) == len(b) and all(x[:-1] == y[:-1] and x[-1] is not None and abs(x[-1] - y[-1]) <= 1e-9 * max(1, abs(y[-1])) for x, y in zip(a, b))


def score(con, replies: pd.DataFrame) -> pd.DataFrame:
    refs = {q: ref for _, q, ref in questions()}
    out = []
    for r in replies.itertuples():
        form, ref = json.loads(r.form), refs[r.question]
        got = answer(con, form) if form else None
        want = answer(con, ref)
        ok = got is not None and same(got["rows"], want["rows"])
        kind = "right" if ok else "no valid form" if got is None else "declined a fair question" if got["rows"] is None else \
            "answered what it should decline" if want["rows"] is None else "wrong answer"
        out.append({"part": r.part, "question": r.question, "result": kind, "attempts": r.attempts, "answer": got["text"] if got else "", "reference": want["text"]})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["rules", "ollama", "claude"])
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    if a.model:
        ask_all({"rules": Rules, "ollama": Ollama, "claude": Claude}[a.model]())
    if a.score:
        import duckdb
        con, summary = duckdb.connect(str(DB_PATH), read_only=True), []
        for f in sorted(OUT_DIR.glob("ask_*.csv")):
            if f.stem.endswith("_scored") or f.stem == "ask_summary":
                continue
            s = score(con, read_replies(f))
            s.to_csv(f.with_name(f.stem + "_scored.csv"), index=False)
            for part, g in s.groupby("part"):
                summary.append({"model": f.stem[4:], "part": part, "questions": len(g), "right": int((g.result == "right").sum()), **g.result.value_counts().drop("right", errors="ignore").to_dict()})
        pd.DataFrame(summary).fillna(0).to_csv(OUT_DIR / "ask_summary.csv", index=False)
        print(pd.DataFrame(summary).to_string())


if __name__ == "__main__":
    main()
