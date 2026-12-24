"""The report files: every field used exists, and no two names clash in Power BI, which ignores capitals."""
import json
import re

from src.demand.config import ROOT

TABLES = ROOT / "powerbi" / "demand_planning.SemanticModel" / "definition" / "tables"


def names():
    for f in TABLES.glob("*.tmdl"):
        t = f.read_text()
        for kind, word in (("Measure", "measure"), ("Column", "column")):
            for a, b in re.findall(rf"^\t{word} (?:'([^']+)'|(\S+))", t, re.M):
                yield f.stem, kind, a or b


def test_every_report_field_exists():
    known, used = set(names()), set()

    def walk(x):
        if isinstance(x, dict):
            for kind in ("Measure", "Column"):
                if isinstance(x.get(kind), dict) and "Property" in x[kind]:
                    used.add((x[kind]["Expression"]["SourceRef"]["Entity"], kind, x[kind]["Property"]))
            x = list(x.values())
        if isinstance(x, list):
            for y in x:
                walk(y)
    visuals = list((ROOT / "powerbi" / "demand_planning.Report").rglob("visual.json"))
    for f in visuals:
        walk(json.loads(f.read_text()))
    assert len(visuals) >= 18 and used <= known, used - known


def test_names_do_not_clash():
    n = list(names())
    measures = [x[2].lower() for x in n if x[1] == "Measure"]
    assert len(measures) == len(set(measures))
    for t in {x[0] for x in n}:
        inside = [x[2].lower() for x in n if x[0] == t]
        assert len(inside) == len(set(inside)), t


def test_no_personal_paths():
    assert not any("Users" in f.read_text() for f in (ROOT / "powerbi").rglob("*") if f.suffix in (".tmdl", ".json", ".pbip", ".pbir"))
