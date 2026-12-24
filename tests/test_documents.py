"""Figures quoted in the README and documents, compared with the output files."""
import json
import re

import pandas as pd

from src.demand.ask.evaluate import questions, read_replies
from src.demand.ask.layer import check
from src.demand.config import OUT_DIR, ROOT

read = lambda p: (ROOT / p).read_text()
README, MEMO, CARD, PBI = read("README.md"), read("docs/03_review_memo.md"), read("docs/05_ai_card.md"), read("docs/04_powerbi_report.md")
csv = lambda n: pd.read_csv(OUT_DIR / f"{n}.csv")
NAMES = {"ml_median": "ML model, median", "ml_mean": "**ML model (in use)**", "smoothing": "Exponential smoothing", "average_4": "Four-week average",
         "naive": "Repeat last week", "last_year": "Same week last year"}
bold = lambda s: s.replace("**", "")


def test_method_tables():
    k = csv("kpi_method").query("period == 'test'").set_index("method")
    s = csv("stock_at_fill_rate").query("fill_rate == .95").set_index("method").stock_value
    for m, n in NAMES.items():
        fva = "0.0" if m == "naive" else f"{k.fva[m] * 100:+.1f}"
        assert f"| {bold(n)} | {k.wmape[m]:.1%} | {k.bias[m]:+.1%} | {fva} |" in bold(MEMO), m
        if m not in ("ml_median", "last_year"):
            assert f"| {bold(n)} | {k.wmape[m]:.1%} | {k.bias[m]:+.1%} | ${s[m] / 1000:,.0f}k |" in bold(README), m
    assert f"{1 - s['ml_mean'] / s['naive']:.0%} less stock than repeating last week, and {1 - s['ml_mean'] / s['smoothing']:.0%} less than" in README
    d = csv("kpi_method").query("period == 'dev'").set_index("method")
    assert f"({d.wmape['ml_median']:.1%} against {d.wmape['ml_mean']:.1%}) but under-forecast by {-d.bias['ml_median']:.1%}, against {-d.bias['ml_mean']:.1%}" in read("docs/02_method.md")


def test_exceptions_and_override():
    e, r, o = csv("exception_share").sum(), csv("exception_reasons").set_index("reason"), csv("override_test").set_index("reason")
    assert f"**{e.listed / e.series:.0%} of items hold {e.listed_value / e.error_value:.0%} of the cost" in README
    assert f"attached to {1 - r['items']['No single reason'] / r['items'].sum():.0%} of them" in MEMO
    a = o.loc["All"]
    assert f"from {a.wmape_before:.1%} to {a.wmape_after:.1%}" in README and f"from {a.wmape_before:.1%} to {a.wmape_after:.1%}" in MEMO
    assert (o.wmape_after > o.wmape_before).all()                            # "worse for every reason"
    for t in (f"{e.listed:,.0f}", f"${e.listed_value:,.0f}", f"{e.listed_value / e.error_value:.1%}"):
        assert t in PBI


def test_wins_and_horizon():
    g = csv("kpi_group")
    p = g.pivot_table(index=["cat_id", "dept_id", "store_id"], columns="method", values="wmape")
    assert (p.ml_mean < p.smoothing).all() and len(p) == 3 + 7 + 10
    h = csv("kpi_horizon").query("method == 'ml_mean'").set_index("horizon").wmape
    assert f"{h[1]:.1%} one week ahead, {h[4]:.1%} four weeks ahead" in MEMO


def test_question_scores():
    s = csv("ask_summary").set_index(["model", "part"]).right
    ai, rules = "ollama_qwen3_4b_instruct", "keyword_rules_no_ai"
    assert f"| Keyword rules, no AI | {s[rules, 'tuning']} | {s[rules, 'unseen']} |" in CARD
    assert f"| Local model, final instructions | {s[ai, 'tuning']} | {s[ai, 'unseen']} |" in bold(CARD)
    assert f"**{s[ai, 'unseen']} right**, against {s[rules, 'unseen']} for keyword rules" in README


def test_first_run_scores(real):
    from src.demand.ask.evaluate import score
    r = score(real, read_replies(OUT_DIR / "ask_history" / "run1.csv")).query("result == 'right'").groupby("part").size()
    assert f"| Local model, first instructions | {r['tuning']} | {r['unseen']} |" in CARD


def test_saved_replies_cover_every_question_and_only_valid_forms_ran():
    r = read_replies(OUT_DIR / "ask_ollama_qwen3_4b_instruct.csv")
    assert list(r.question) == [q for _, q, _ in questions()]
    assert all(f is None or check(f) == [] for f in map(json.loads, r.form))


def test_wins_every_week(real):
    n, wins = real.execute("""WITH w AS (SELECT method, target_week, SUM(abs_error) / SUM(units) AS e FROM kpi_cell WHERE period = 'test' GROUP BY ALL)
        SELECT COUNT(*), SUM(CASE WHEN a.e < b.e THEN 1 ELSE 0 END) FROM w a JOIN w b USING (target_week) WHERE a.method = 'ml_mean' AND b.method = 'smoothing'""").fetchone()
    assert (n, wins) == (52, 52)


def test_test_count_in_readme(request):
    if len({i.fspath for i in request.session.items}) == len(list((ROOT / "tests").glob("test_*.py"))):          # full run only
        assert int(re.search(r"# (\d+) tests", README).group(1)) == len(request.session.items)
