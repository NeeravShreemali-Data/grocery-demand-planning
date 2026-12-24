"""The semantic layer: the only measures, groupings and filters a question can use, and the SQL behind them.

A model never writes SQL and never writes a figure. It fills in a small form; this file checks the form,
builds the query and writes the answer.
"""
MEASURES = {                                  # name: (SQL over kpi_cell, words, format)
    "wmape": ("SUM(abs_error) / SUM(units)", "WMAPE", "{:.1%}"),
    "bias": ("SUM(error) / SUM(units)", "forecast bias", "{:+.1%}"),
    "error_value": ("SUM(error_value)", "value of forecast errors", "${:,.0f}"),
    "units": ("SUM(units)", "units sold", "{:,.0f}"),
}
ADD_UP = {"error_value", "units"}             # totals: every week has 4 forecasts, so count only one of them (1 week ahead)
STORES = [f"{s}_{i}" for s, n in (("CA", 4), ("TX", 3), ("WI", 3)) for i in range(1, n + 1)]
DIMENSIONS = {
    "category": ("cat_id", ["FOODS", "HOBBIES", "HOUSEHOLD"]),
    "department": ("dept_id", ["FOODS_1", "FOODS_2", "FOODS_3", "HOBBIES_1", "HOBBIES_2", "HOUSEHOLD_1", "HOUSEHOLD_2"]),
    "store": ("store_id", STORES),
    "state": ("state_id", ["CA", "TX", "WI"]),
    "weeks_ahead": ("horizon", ["1", "2", "3", "4"]),
    "month": ("month", ["2015-06", "2015-07", "2015-08", "2015-09", "2015-10", "2015-11", "2015-12", "2016-01", "2016-02", "2016-03", "2016-04", "2016-05", "2016-06"]),
    "method": ("method", ["ml_mean", "ml_median", "smoothing", "average_4", "last_year", "naive"]),
}
DEFAULT_METHOD = "ml_mean"
KEYS = {"can_answer", "measure", "group_by", "filters", "order", "limit"}


def check(form) -> list[str]:
    """Problems with a form, in words the model can act on. An empty list means it may run."""
    if not isinstance(form, dict):
        return ["the reply is not a JSON object"]
    if form.get("can_answer") is False:
        return []
    p = [f"unknown field '{k}'" for k in form if k not in KEYS]
    if form.get("can_answer") is not True:
        p.append("can_answer must be true or false")
    if form.get("measure") not in MEASURES:
        p.append(f"measure must be one of {', '.join(MEASURES)}")
    g = form.get("group_by")
    if g is not None and g not in DIMENSIONS:
        p.append(f"group_by must be null or one of {', '.join(DIMENSIONS)}")
    f = form.get("filters") or {}
    if not isinstance(f, dict):
        return p + ["filters must be an object"]
    for k, v in f.items():
        if k not in DIMENSIONS:
            p.append(f"unknown filter '{k}'")
        elif str(v) not in DIMENSIONS[k][1]:
            p.append(f"'{v}' is not a {k}; use one of {', '.join(DIMENSIONS[k][1])}")
    if form.get("order") not in (None, "highest", "lowest"):
        p.append("order must be null, highest or lowest")
    n = form.get("limit")
    if n is not None and not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 20):
        p.append("limit must be null or a whole number from 1 to 20")
    return p


def to_sql(form):
    """Only names from the lists above reach the SQL text; values go in as parameters."""
    expr = MEASURES[form["measure"]][0]
    f = {k: str(v) for k, v in (form.get("filters") or {}).items()}
    g = form.get("group_by")
    if "method" not in f and g != "method":
        f["method"] = DEFAULT_METHOD
    if form["measure"] in ADD_UP and "weeks_ahead" not in f and g != "weeks_ahead":
        f["weeks_ahead"] = "1"
    where = " AND ".join(["period = 'test'"] + [f"CAST({DIMENSIONS[k][0]} AS VARCHAR) = ?" for k in f])
    if not g:
        return f"SELECT {expr} AS value FROM kpi_cell WHERE {where}", list(f.values())
    col = DIMENSIONS[g][0]
    order = {"highest": "value DESC", "lowest": "value ASC"}.get(form.get("order"), "grp")
    limit = f" LIMIT {int(form['limit'])}" if form.get("limit") else ""
    return f"SELECT CAST({col} AS VARCHAR) AS grp, {expr} AS value FROM kpi_cell WHERE {where} GROUP BY {col} ORDER BY {order}, grp{limit}", list(f.values())


def answer(con, form) -> dict:
    """Runs the form. Returns the rows and a sentence written by code."""
    if check(form):
        raise ValueError("; ".join(check(form)))
    if form["can_answer"] is False:
        return {"rows": None, "text": "I can't answer that from the forecast results."}
    sql, args = to_sql(form)
    rows = con.execute(sql, args).fetchall()
    name, fmt = MEASURES[form["measure"]][1:]
    f = dict(form.get("filters") or {})
    method = f.pop("method", None if form.get("group_by") == "method" else DEFAULT_METHOD)
    if form["measure"] == "units":
        method = None
    elif form["measure"] in ADD_UP and "weeks_ahead" not in f and form.get("group_by") != "weeks_ahead":
        f["weeks_ahead"] = 1
    scope = ", ".join([f"{k.replace('_', ' ')} {v}" for k, v in f.items()] + ([f"method {method}"] if method else []) + ["last 52 weeks" if "month" not in f else ""]).strip(", ")
    if form.get("group_by"):
        body = "; ".join(f"{g}: {fmt.format(v)}" for g, v in rows)
    else:
        body = fmt.format(rows[0][0]) if rows[0][0] is not None else "no data"
    return {"rows": rows, "text": f"{name[0].upper() + name[1:]} ({scope}): {body}"}
