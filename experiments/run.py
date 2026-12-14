"""Translate the policies, judge every case and score each method.

python experiments/run.py             full run, slow on a CPU
python experiments/run.py --seeds 1   quick check

Model answers are saved in results/cache, so a second run takes seconds.
"""

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loophole_finder.checker import allowed_cases, gold_cases, score  # noqa: E402
from loophole_finder.domains import DOMAINS  # noqa: E402
from loophole_finder.judge import judge  # noqa: E402
from loophole_finder.llm import LLM  # noqa: E402
from loophole_finder.parser import parse  # noqa: E402
from loophole_finder.repair import complete, repair  # noqa: E402
from loophole_finder.translate import STYLES, translate  # noqa: E402

RESULTS = ROOT / "results"


def write_csv(name, rows):
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    # The log may contain symbols like ∧ that Windows cannot write by default.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["gemma4:latest", "qwen3.5:latest"])
    parser.add_argument("--seeds", type=int, default=3)
    args = parser.parse_args()
    llms = [LLM(m, RESULTS / "cache" / f"{m.replace(':', '-')}.json") for m in args.models]

    translations = []
    for llm in llms:
        for domain in DOMAINS.values():
            for style in STYLES:
                for seed in range(args.seeds):
                    texts, error = translate(llm, domain, style, seed)
                    print("translate", llm.model, domain.name, style, seed,
                          error or "ok", flush=True)
                    translations.append({
                        "translator": llm.model, "domain": domain.name, "style": style,
                        "seed": seed, "failed": bool(error), "formulas": texts})
    RESULTS.mkdir(exist_ok=True)
    write_csv("translations.csv", translations)

    scores, accuracy = [], []
    for llm in llms:
        for domain in DOMAINS.values():
            table = {}
            for number, case in enumerate(domain.cases(), 1):
                table[tuple(case.values())] = judge(llm, domain, case)
                if number % 12 == 0:
                    print("judge", llm.model, domain.name, number, flush=True)

            def is_allowed(case):
                return table[tuple(case.values())]

            gold = gold_cases(domain)
            accuracy.append({"judge": llm.model, "domain": domain.name, "cases": len(gold),
                             **score(list(table.values()), gold)})

            for item in translations:
                if item["domain"] != domain.name or item["failed"]:
                    continue
                rules = [parse(text, domain) for text in item["formulas"]]
                completed = complete(rules, domain)
                methods = {
                    "raw translation": rules,
                    "completion": completed,
                    "loophole finder": repair(rules, domain, is_allowed)[0],
                    "finder + completion": repair(completed, domain, is_allowed)[0],
                }
                for method, final in methods.items():
                    scores.append({
                        "judge": llm.model, "translator": item["translator"],
                        "domain": domain.name, "style": item["style"], "seed": item["seed"],
                        "method": method, **score(allowed_cases(final, domain), gold)})
            # Save after every domain so partial results are never lost.
            write_csv("judge_accuracy.csv", accuracy)
            if scores:
                write_csv("scores.csv", scores)


if __name__ == "__main__":
    main()
