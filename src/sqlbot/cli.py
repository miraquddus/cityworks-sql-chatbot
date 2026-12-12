"""Command-line chat: `python -m sqlbot.cli` for a chat loop, or pass a question as an argument."""

from __future__ import annotations

import argparse
from pathlib import Path

from .agent import SQLAgent, history_from_turns, make_client
from .db import DEFAULT_DB, connect_readonly


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about DC DOT work orders.")
    parser.add_argument("question", nargs="*", help="Ask one question and exit.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--show-sql", action="store_true", help="Print the SQL that was run.")
    args = parser.parse_args()

    agent = SQLAgent(make_client(), connect_readonly(args.db))

    if args.question:
        _print(agent.ask(" ".join(args.question)), args.show_sql)
        return

    print("Ask about DC DOT work orders. Type 'quit' to exit.\n")
    turns: list[tuple[str, str]] = []
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"quit", "exit", "q"}:
            break
        if not question:
            continue
        result = agent.ask(question, history_from_turns(turns[-4:]))
        _print(result, args.show_sql)
        turns.append((question, result.answer))


def _print(result, show_sql: bool) -> None:
    print(f"\nBot: {result.answer}\n")
    if show_sql:
        for q in result.queries:
            print(f"  SQL: {q.sql}")
            if "error" in q.result:
                print(f"  -> {q.result['error']}")
        print()


if __name__ == "__main__":
    main()
