"""Write the three report pages as Power BI project files, so the report can be read and compared as text."""
import json
import shutil

from .config import ROOT

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
BLUE, ORANGE, GREEN, TEXT, MUTED = "#257DE0", "#F47230", "#00B894", "#191919", "#666666"
W, H, M = 1280, 720, 24


def lit(v):
    s = ("true" if v else "false") if isinstance(v, bool) else f"{v}D" if isinstance(v, (int, float)) else "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(c):
    return {"solid": {"color": lit(c)}}


def props(selector=None, **kw):
    return [{"properties": {k: v if isinstance(v, dict) else lit(v) for k, v in kw.items()}, **({"selector": selector} if selector else {})}]


def field(ref, name=None):
    """'table[column]' or 'table.Measure', as Power BI writes it."""
    if ref.endswith("]"):
        t, c = ref[:-1].split("[")
        kind = "Column"
    else:
        t, c = ref.split(".", 1)
        kind = "Measure"
    p = {"field": {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}, "queryRef": f"{t}.{c}", "nativeQueryRef": c}
    if name:
        p["displayName"] = name
    if kind == "Column":
        p["active"] = True
    return p


def visual(kind, box, roles, title=None, objects=None, sort=None, alt=None):
    x, y, w, h = box
    q = {"queryState": {r: {"projections": [field(*(f if isinstance(f, tuple) else (f,))) for f in fs]} for r, fs in roles.items()}}
    if kind == "tableEx":                      # in a table, "active" on one column hides all the others
        for p in q["queryState"]["Values"]["projections"]:
            p.pop("active", None)
    if sort:
        q["sortDefinition"] = {"sort": [{"field": field(sort[0])["field"], "direction": sort[1]}], "isDefaultSort": False}
    c = {"title": props(show=True, text=title, fontSize=11, bold=True, fontColor=color(TEXT)) if title else props(show=False),
         "background": props(show=True, color=color("#FFFFFF"), transparency=0),
         "border": props(show=True, color=color("#E5E5E5"), radius=4)}
    if alt:
        c["general"] = props(altText=alt)
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h},
            "visual": {"visualType": kind, "query": q, "objects": objects or {}, "visualContainerObjects": c, "drillFilterOtherVisuals": True}}


def text(box, *runs):
    x, y, w, h = box
    paras = [{"textRuns": [{"value": v, "textStyle": {"fontSize": f"{s}pt", "color": c, **({"fontWeight": "bold"} if b else {})}}]} for v, s, c, b in runs]
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]}, "drillFilterOtherVisuals": True}}


def heading(title, sub, w=W - 2 * M):
    return text((M, 12, w, 76), (title, 18, TEXT, True), (sub, 10, MUTED, False))


def cards(items, y=96, h=92, gap=12):
    w = (W - 2 * M - gap * (len(items) - 1)) / len(items)
    return [visual("card", (round(M + i * (w + gap)), y, round(w), h), {"Values": [m]}, title=t,
                   objects={"labels": props(fontSize=24, color=color(TEXT), labelDisplayUnits=1), "categoryLabels": props(show=False)})
            for i, (t, m) in enumerate(items)]


F, X, C = "kpi_cell.", "exceptions.", "stock_curve."
METHODS = [("ML model (in use)", BLUE), ("Four-week average", MUTED), ("Repeat last week", ORANGE)]


def by_method(ref):
    """One colour per method, whatever is filtered."""
    return sum((props({"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": {"Column": {"Expression": {"SourceRef": {"Entity": "dim_method"}}, "Property": "method_name"}},
                                                         "Right": {"Literal": {"Value": "'" + m + "'"}}}}}]}, **{ref: color(c)}) for m, c in METHODS), [])


def pages():
    half, third = (W - 2 * M - 12) // 2, (W - 2 * M - 24) // 3
    cat = visual("slicer", (W - M - 220, 16, 220, 64), {"Values": ["dim_category[cat_id]"]}, objects={"data": props(mode="Dropdown"), "header": props(show=True, text="Category")})
    review = visual("slicer", (W - M - 452, 16, 220, 64), {"Values": ["dim_review[Review period]"]}, objects={"data": props(mode="Dropdown"), "header": props(show=True, text="Review period")})
    p1 = [heading("Does the forecast beat repeating last week?", "Walmart M5 data, last 52 weeks. Forecasts 1 to 4 weeks ahead for each item in each store", 900), cat,
          *cards([("WMAPE, ML model", F + "WMAPE in use"), ("WMAPE, repeat last week", F + "WMAPE naive"), ("Forecast value added, points", F + "Forecast Value Added pts"), ("Bias, ML model", F + "Bias in use")]),
          visual("lineChart", (M, 200, 740, 496), {"Category": ["dim_week[week_start]"], "Series": ["dim_method[method_name]"], "Y": [F + "WMAPE"]}, title="WMAPE by week",
                 objects={"dataPoint": by_method("fill"), "lineStyles": props(strokeWidth=2), "legend": props(show=True, position="Top", showTitle=False), "valueAxis": props(showAxisTitle=False), "categoryAxis": props(showAxisTitle=False)},
                 sort=("dim_week[week_start]", "Ascending"), alt="Line chart of forecast error by week for three methods"),
          visual("tableEx", (M + 752, 200, W - 2 * M - 752, 206), {"Values": [("kpi_cell[dept_id]", "Department"), (F + "WMAPE in use", "WMAPE"), (F + "Forecast Value Added pts", "FVA, pts"), (F + "Bias in use", "Bias")]}, title="By department",
                 objects={"total": props(totals=False), "values": props(fontSize=10), "columnHeaders": props(fontSize=10)}, sort=(F + "WMAPE in use", "Descending")),
          visual("clusteredBarChart", (M + 752, 418, W - 2 * M - 752, 278), {"Category": ["kpi_cell[store_id]"], "Y": [F + "WMAPE in use"]}, title="WMAPE by store",
                 objects={"dataPoint": props(fill=color(BLUE)), "labels": props(show=True, fontSize=9, color=color(TEXT)), "valueAxis": props(show=False, gridlineShow=False), "categoryAxis": props(showAxisTitle=False, minCategoryWidth=20)}, sort=(F + "WMAPE in use", "Descending"))]
    p2 = [heading("Which forecasts should planners check first?", "The 100 items per category with the most costly errors in each 4-week review", 760), review, cat,
          *cards([("Items on the list", X + "Listed Items"), ("Value of their errors", X + "Listed Error Value"), ("Share of all error value", X + "Share of Error Value"), ("Forecast too high", X + "Share Over-forecast")]),
          visual("tableEx", (M, 200, 800, 496), {"Values": [("dim_review[Review period]", "Review, from week of"), ("exceptions[item_id]", "Item"), ("exceptions[store_id]", "Store"), ("exceptions[reason]", "Reason"), (X + "Units in Review", "Sold"), (X + "Forecast in Review", "Forecast"), (X + "Listed Error Value", "Error value")]},
                 title="Exceptions, most costly first", objects={"total": props(totals=False), "values": props(fontSize=10), "columnHeaders": props(fontSize=10)}, sort=(X + "Listed Error Value", "Descending")),
          visual("clusteredBarChart", (M + 812, 200, W - 2 * M - 812, 496), {"Category": ["exceptions[reason]"], "Y": [X + "Listed Error Value"]}, title="Error value by reason",
                 objects={"dataPoint": props(fill=color(BLUE)), "labels": props(show=True, fontSize=9, color=color(TEXT), labelDisplayUnits=1000, labelPrecision=0), "valueAxis": props(show=False, gridlineShow=False), "categoryAxis": props(showAxisTitle=False)}, sort=(X + "Listed Error Value", "Descending"))]
    p3 = [heading("What is a better forecast worth in stock?", "Simulated: every method runs the same 52 weeks, with one week between ordering and delivery"),
          visual("scatterChart", (M, 100, 780, 596), {"Category": ["stock_curve[z]"], "Series": ["dim_method[method_name]"], "X": [(C + "Fill Rate", "Fill rate")], "Y": [(C + "Stock Value $k", "Average stock, $ thousand")]},
                 title="Stock needed for each fill rate", objects={"dataPoint": by_method("fill"), "legend": props(show=True, position="Top", showTitle=False), "bubbles": props(bubbleSize=-10)}),
          visual("tableEx", (M + 792, 100, W - 2 * M - 792, 240), {"Values": [("dim_method[method_name]", "Method"), ("stock_curve.Stock at 95% $k", "Stock, $k"), ("stock_curve.Weeks at 95%", "Weeks of supply")]}, title="Stock for a 95% fill rate",
                 objects={"total": props(totals=False), "values": props(fontSize=10), "columnHeaders": props(fontSize=10)}, sort=("stock_curve.Stock at 95% $k", "Ascending")),
          text((M + 792, 352, W - 2 * M - 792, 344), ("How to read this", 12, TEXT, True), ("Fill rate is the share of units wanted that were on the shelf.", 11, TEXT, False),
               ("Lower and further right is better: less stock for the same service.", 11, TEXT, False),
               ("Recorded sales stand in for demand. When a shelf was empty, the true demand is unknown.", 11, TEXT, False), ("Stock is valued at shelf price, not cost.", 11, TEXT, False))]
    return [("accuracy", "Forecast accuracy", p1), ("exceptions", "Exception list", p2), ("stock", "Stock", p3)]


def files():
    d, rep = SCHEMA + "item/report/definition/", "demand_planning.Report/"
    ps = pages()
    out = {"demand_planning.pbip": {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                    "artifacts": [{"report": {"path": "demand_planning.Report"}}], "settings": {"enableAutoRecovery": True}},
           rep + "definition.pbir": {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                     "datasetReference": {"byPath": {"path": "../demand_planning.SemanticModel"}}},
           rep + "definition/version.json": {"$schema": d + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
           rep + "definition/report.json": {"$schema": d + "report/2.0.0/schema.json", "themeCollection": {}},
           rep + "definition/pages/pages.json": {"$schema": d + "pagesMetadata/1.0.0/schema.json", "pageOrder": [p[0] for p in ps], "activePageName": ps[0][0]}}
    for pid, name, vs in ps:
        base = f"{rep}definition/pages/{pid}/"
        out[base + "page.json"] = {"$schema": d + "page/2.0.0/schema.json", "name": pid, "displayName": name, "displayOption": "FitToPage", "height": H, "width": W,
                                   "objects": {"background": props(color=color("#F7F7F7"), transparency=0)}}
        for i, v in enumerate(vs):
            vid = f"{pid}_{i:02d}"
            v = json.loads(json.dumps(v))
            v["position"].update(z=i * 1000, tabOrder=i * 1000)
            out[f"{base}visuals/{vid}/visual.json"] = {"$schema": d + "visualContainer/2.0.0/schema.json", "name": vid, **v}
    return out


def write_report():
    root = ROOT / "powerbi"
    shutil.rmtree(root / "demand_planning.Report", ignore_errors=True)
    for f, body in files().items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(json.dumps(body, indent=2) + "\n")
