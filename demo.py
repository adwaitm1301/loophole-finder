"""A small web page to show how a loophole is found and closed.

python demo.py, then open http://127.0.0.1:8000

It reuses the saved translations and judge answers, so no model has to run.
"""

import ast
import csv
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from loophole_finder.checker import allowed_cases, gold_cases, score  # noqa: E402
from loophole_finder.domains import DOMAINS  # noqa: E402
from loophole_finder.guard import Guard  # noqa: E402
from loophole_finder.judge import judge  # noqa: E402
from loophole_finder.llm import LLM  # noqa: E402
from loophole_finder.parser import parse  # noqa: E402
from loophole_finder.repair import repair  # noqa: E402

RESULTS = ROOT / "results"
JUDGES = {m: LLM(m, RESULTS / "cache" / f"{m.replace(':', '-')}.json")
          for m in ("qwen3.5:latest", "gemma4:latest")}
with (RESULTS / "translations.csv").open(encoding="utf-8") as file:
    TRANSLATIONS = [row for row in csv.DictReader(file) if row["failed"] == "False"]

STYLE = """
body { font-family: system-ui, sans-serif; max-width: 760px; margin: 24px auto; padding: 0 16px }
select, button { font: inherit; margin: 2px 0 8px; max-width: 100% }
pre { background: #f4f4f4; padding: 12px; white-space: pre-wrap }
table { border-collapse: collapse; margin-bottom: 16px }
td, th { border: 1px solid #ccc; padding: 6px 12px; text-align: left }
.yes { color: #006300 } .no { color: #b00020 }
"""


def select(name, options, chosen):
    items = "".join(
        f'<option value="{escape(value)}"{" selected" if value == chosen else ""}>'
        f"{escape(label)}</option>" for value, label in options)
    return f'<select name="{name}">{items}</select>'


def word(allowed):
    return '<b class="yes">ALLOWED</b>' if allowed else '<b class="no">BLOCKED</b>'


def render(query):
    """Build the whole page from the choices in the address bar."""
    domain = DOMAINS.get(query.get("domain"), DOMAINS["cancel"])
    judge_name = query.get("judge") if query.get("judge") in JUDGES else "qwen3.5:latest"
    rows = {str(i): row for i, row in enumerate(TRANSLATIONS) if row["domain"] == domain.name}
    # Start with a translation that shows the problem well (gemma4, plain, seed 1).
    number = query.get("translation")
    if number not in rows:
        number = next((i for i, r in rows.items() if r["style"] == "plain" and r["seed"] == "1"),
                      next(iter(rows)))
    texts = ast.literal_eval(rows[number]["formulas"])

    rules = [parse(text, domain) for text in texts]
    verdicts = {}

    def is_allowed(case):
        key = tuple(case.values())
        if key not in verdicts:
            verdicts[key] = judge(JUDGES[judge_name], domain, case)
        return verdicts[key]

    fixed, patterns = repair(rules, domain, is_allowed)
    cases, gold = domain.cases(), gold_cases(domain)
    before, after = allowed_cases(rules, domain), allowed_cases(fixed, domain)

    # Without chosen facts, show a loophole if there is one.
    loopholes = [c for c, is_open in zip(cases, before) if is_open and not is_allowed(c)]
    case = (loopholes or cases)[0]
    case = {name: {str(v): v for v in var.values}.get(query.get(name), case[name])
            for name, var in domain.variables.items()}
    index = cases.index(case)

    translation_labels = [
        (i, f"{r['translator']}, {r['style']} prompt, seed {r['seed']}") for i, r in rows.items()]
    top = (
        "<form>Rule " + select("domain", [(n, n) for n in DOMAINS], domain.name)
        + " Judge " + select("judge", [(n, n) for n in JUDGES], judge_name)
        + "<br>Translation " + select("translation", translation_labels, number)
        + " <button>Load</button></form>")

    hidden = "".join(
        f'<input type="hidden" name="{k}" value="{escape(v)}">'
        for k, v in (("domain", domain.name), ("judge", judge_name), ("translation", number)))
    facts = "".join(
        select(name, [(str(v), var.phrases[var.values.index(v)]) for v in var.values],
               str(case[name])) + "<br>"
        for name, var in domain.variables.items())

    counts = "".join(
        f"<tr><th>{label}</th><td>{s['loopholes']}</td><td>{s['wrong_blocks']}</td></tr>"
        for label, s in (("Before", score(before, gold)), ("After", score(after, gold))))

    warning = Guard(rules, domain).warning()
    learned = "".join(
        f"<li>Block when: {escape(' '.join(domain.describe(p).replace('- ', '').split()) or 'always')}</li>"
        for p in patterns)

    return f"""<!doctype html><meta charset="utf-8"><title>loophole-finder</title>
<style>{STYLE}</style>
<h1>loophole-finder</h1>
<p>A model turned an English policy into logic. Z3 checks what that logic allows.</p>
{top}
<h2>1. The policy (English)</h2><pre>{escape(domain.policy)}</pre>
<h2>2. What the model wrote</h2><pre>{escape(chr(10).join(texts))}</pre>
<p class="no">{escape(warning)}</p>
<h2>3. Try a situation: may the agent {escape(domain.action)}?</h2>
<form>{hidden}{facts}<button>Check</button></form>
<table>
<tr><th>Model's logic</th><td>{word(before[index])}</td></tr>
<tr><th>Judge reads the English</th><td>{word(is_allowed(case))}</td></tr>
<tr><th>After closing loopholes</th><td>{word(after[index])}</td></tr>
<tr><th>Reference (hand written)</th><td>{word(gold[index])}</td></tr>
</table>
<h2>4. All {len(cases)} situations</h2>
<table><tr><th></th><th>Loopholes</th><th>Wrong blocks</th></tr>{counts}</table>
<p>The finder closed {len(loopholes)} loopholes with {len(patterns)} rules:</p>\n<ul>{learned}</ul>
"""


class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/":
            self.send_error(404)
            return
        body = render(dict(parse_qsl(url.query))).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("Open http://127.0.0.1:8000 (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", 8000), Page).serve_forever()
