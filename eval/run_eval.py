"""Run the chatbot on every question in questions.json and score execution accuracy.

Usage:  python eval/run_eval.py            (needs ANTHROPIC_API_KEY and data/cityworks.duckdb)
Writes: eval/results.json and eval/RESULTS.md
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from compare import result_contains, results_match  # noqa: E402

from sqlbot.agent import DEFAULT_MODEL, SQLAgent, make_client  # noqa: E402
from sqlbot.db import DEFAULT_DB, connect_readonly  # noqa: E402

HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--only", nargs="*", help="Run only these question ids.")
    args = parser.parse_args()

    questions = json.loads((HERE / "questions.json").read_text())
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]

    con = connect_readonly(args.db)
    agent = SQLAgent(make_client(), con, model=args.model)

    records = []
    for q in questions:
        gold = con.execute(q["gold_sql"]).fetchall()
        start = time.time()
        try:
            result = agent.ask(q["question"])
        except Exception as err:  # one API error should not end the whole evaluation
            print(f"{q['id']} ERROR {err}")
            records.append({"id": q["id"], "question": q["question"], "passed": False,
                            "answer_in_results": False, "answer": "",
                            "final_sql": None, "n_queries": 0, "n_failed_queries": 0, "steps": 0,
                            "tokens": 0, "seconds": round(time.time() - start, 1), "error": str(err)[:300]})
            continue
        ok_queries = [x for x in result.queries if "error" not in x.result]
        final = ok_queries[-1].result["rows"] if ok_queries else None
        gold_rows = [list(r) for r in gold]
        passed = final is not None and results_match(gold_rows, final)
        contained = any(result_contains(gold_rows, x.result["rows"]) for x in ok_queries)
        records.append({
            "id": q["id"],
            "question": q["question"],
            "passed": passed,
            "answer_in_results": contained,
            "answer": result.answer,
            "all_sql": [x.sql for x in result.queries],
            "final_sql": ok_queries[-1].sql if ok_queries else None,
            "n_queries": len(result.queries),
            "n_failed_queries": len(result.queries) - len(ok_queries),
            "steps": result.steps,
            "tokens": result.input_tokens + result.output_tokens,
            "seconds": round(time.time() - start, 1),
        })
        print(f"{q['id']} {'PASS' if passed else 'FAIL'} {'IN' if contained else '--'}  {q['question']}")

    n_pass = sum(r["passed"] for r in records)
    summary = {
        "model": args.model,
        "n_questions": len(records),
        "n_passed": n_pass,
        "execution_accuracy": round(n_pass / len(records), 3) if records else None,
        "n_answer_in_results": sum(r["answer_in_results"] for r in records),
        "answer_in_results_rate": round(sum(r["answer_in_results"] for r in records) / len(records), 3) if records else None,
        "mean_steps": round(sum(r["steps"] for r in records) / len(records), 2),
        "mean_tokens": round(sum(r["tokens"] for r in records) / len(records)),
        "records": records,
    }
    (HERE / "results.json").write_text(json.dumps(summary, indent=2))
    (HERE / "RESULTS.md").write_text(_markdown(summary))
    print(f"\nStrict: {n_pass}/{len(records)}; contained: {summary['n_answer_in_results']}/{len(records)}")


def _markdown(s: dict) -> str:
    lines = [
        "# Evaluation results",
        "",
        f"Model: `{s['model']}`  ",
        f"Strict execution accuracy (final query returns exactly the gold rows): **{s['n_passed']}/{s['n_questions']} "
        f"({s['execution_accuracy']:.0%})**  ",
        f"Gold answer contained in the bot's query results: **{s['n_answer_in_results']}/{s['n_questions']} "
        f"({s['answer_in_results_rate']:.0%})**  ",
        f"Mean model calls per question: {s['mean_steps']} · mean tokens: {s['mean_tokens']:,}",
        "",
        "| ID | Strict | Contained | Question | Queries (failed) |",
        "|---|---|---|---|---|",
    ]
    for r in s["records"]:
        lines.append(
            f"| {r['id']} | {'✅' if r['passed'] else '❌'} | {'✅' if r['answer_in_results'] else '❌'} | {r['question']} | "
            f"{r['n_queries']} ({r['n_failed_queries']}) |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
