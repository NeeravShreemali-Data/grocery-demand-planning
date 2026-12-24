"""Turns a planner's question into the form. Three ways: Claude, a local model, or keyword rules (no AI)."""
import json
import os
import re
import urllib.request

from .layer import DIMENSIONS, MEASURES, check

SYSTEM = f"""You turn a demand planner's question into a JSON form. You never answer the question yourself.

The data: forecast results for the last 52 weeks (June 2015 to June 2016) for 10 US stores.
Fields of the form:
- can_answer: true, or false when the question needs anything the form cannot express: causes ("why"), advice
  or how much to order, future sales, stock levels, product names, costs or profit, other countries or periods, or changing data.
- measure: {", ".join(MEASURES)}.
  wmape: any question about accuracy or the size of forecast error ("most accurate" means lowest wmape).
  bias: forecasting too high or too low, over- or under-forecasting.
  error_value: only when the question asks for forecast errors in dollars, cost or value.
  units: any question about units, sales or how much was sold. Never use error_value for sales.
- group_by: null, or one of {", ".join(DIMENSIONS)}. Use it when the question compares or ranks groups.
- filters: an object that limits the data, using these exact values:
{chr(10).join(f"  {k}: {', '.join(v)}" for k, (_, v) in DIMENSIONS.items())}
  Foods, hobbies and household are categories. A department always has a number, such as FOODS_1.
- order: null, "highest" or "lowest". Use it when the question asks for a ranking, the best or the worst.
- limit: null, or how many groups to return (1 when the question asks for the single best or worst).

Methods: ml_mean is the forecast in use; filter on method only when the question names another method.
"ml_median" is the median model, "smoothing" exponential smoothing, "average_4" the four-week average,
"last_year" same week last year, "naive" repeating last week.

Examples:
"How accurate were we in Texas?" -> {{"can_answer": true, "measure": "wmape", "group_by": null, "filters": {{"state": "TX"}}, "order": null, "limit": null}}
"How many units were sold in store CA_2 in March 2016?" -> {{"can_answer": true, "measure": "units", "group_by": null, "filters": {{"store": "CA_2", "month": "2016-03"}}, "order": null, "limit": null}}
"Is the household forecast too high?" -> {{"can_answer": true, "measure": "bias", "group_by": null, "filters": {{"category": "HOUSEHOLD"}}, "order": null, "limit": null}}
"Rank departments by bias, highest first" -> {{"can_answer": true, "measure": "bias", "group_by": "department", "filters": {{}}, "order": "highest", "limit": null}}
"Why did we over-forecast?" -> {{"can_answer": false}}
Reply with the JSON only."""


def _post(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={"content-type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class Claude:
    def __init__(self):
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise RuntimeError("Set ANTHROPIC_API_KEY to use Claude.")
        self.model = os.environ.get("DEMAND_CLAUDE_MODEL", "claude-sonnet-5-6")
        self.name = f"anthropic:{self.model}"

    def reply(self, messages):
        d = _post("https://api.anthropic.com/v1/messages", {"model": self.model, "max_tokens": 400, "system": SYSTEM, "messages": messages},
                  {"x-api-key": self.key, "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in d["content"])


class Ollama:
    """A local open-weight model, so questions and results stay on the computer."""

    def __init__(self):
        self.model = os.environ.get("DEMAND_LOCAL_MODEL", "qwen3:4b-instruct")
        self.name = f"ollama:{self.model}"

    def reply(self, messages):
        d = _post("http://localhost:11434/api/chat", {"model": self.model, "stream": False, "format": "json", "options": {"temperature": 0, "num_predict": 300},
                                                      "messages": [{"role": "system", "content": SYSTEM}, *messages]})
        return d["message"]["content"]


class Rules:
    """No AI: keywords only. The bar a model has to clear."""

    name = "keyword rules (no AI)"

    def reply(self, messages):
        q = messages[0]["content"].lower()
        if re.search(r"\b(why|should|recommend|next (?:week|month|year)|profit|stock|delete|canad\w+)\b", q):
            return '{"can_answer": false}'
        m = "bias" if re.search(r"bias|over-?forecast|under-?forecast|too (?:high|low|much)", q) else "error_value" if re.search(r"\$|dollar|cost|value", q) else \
            "units" if re.search(r"units|sold|sell|sales", q) else "wmape"
        f = {}
        for k, (_, vals) in DIMENSIONS.items():
            for v in sorted(vals, key=len, reverse=True):
                if k in ("store", "department", "category", "method") and re.search(rf"\b{v.lower()}\b", q):
                    f.setdefault(k, v)
        for word, s in (("california", "CA"), ("texas", "TX"), ("wisconsin", "WI")):
            if word in q:
                f["state"] = s
        g = next((k for k in DIMENSIONS if re.search(rf"\b(?:which|by|each|every|per|across|rank|worst|best|top) (?:\w+ )?{k.replace('_', ' ').rstrip('y')}", q)), None)
        order = "highest" if re.search(r"highest|worst|most|top|largest|biggest", q) else "lowest" if re.search(r"lowest|best|least|smallest", q) else None
        return json.dumps({"can_answer": True, "measure": m, "group_by": g, "filters": f, "order": order if g else None, "limit": 1 if g and "which" in q else None})


def parse(text):
    try:
        return json.loads(re.search(r"\{.*\}", text, re.S)[0])
    except (TypeError, ValueError):
        return None


def plan(client, question: str) -> dict:
    """One try, one correction, then give up. A form that fails the check never runs."""
    messages = [{"role": "user", "content": question}]
    first = client.reply(messages)
    form, problems = parse(first), check(parse(first))
    if not problems:
        return {"form": form, "attempts": 1, "problems": [], "replies": [first]}
    messages += [{"role": "assistant", "content": first}, {"role": "user", "content": "That form was rejected: " + "; ".join(problems) + ". Send a corrected form."}]
    second = client.reply(messages)
    form, again = parse(second), check(parse(second))
    return {"form": None if again else form, "attempts": 2, "problems": problems, "replies": [first, second]}
