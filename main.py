"""Run an isolated day, or replay its Mongo outbox after a delivery failure."""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from langsmith import tracing_context

from agents import build_graph, model_chain
from fixtures import CASES, NAMES, NORMAL
from storage import Store, connect, flush


def run(cases, live=False, interactive=False):
    chain = model_chain() if live else None
    with connect() as conn:
        db = Store(conn)
        db.seed()
        graph = build_graph(db, chain)
        calls = []
        for i, (key, text) in enumerate(cases, 1):
            if interactive and i == 1:
                from agents import ASK, OPEN

                key = input(OPEN + " [Enter for no answer] ").strip() or None
                text = input(ASK + " ") if key in ("1", "3") else ""
            state = graph.invoke(dict(customer=i, key=key, text=text))
            db.enqueue(state)
            calls.append(state)
            print(
                f"{i:02} {NAMES[i - 1]:7} {state['action']:10} {state['reason']}",
                state.get("error", ""),
                flush=True,
            )
            if interactive and i == 1:
                print(*state["transcript"], sep="\n")
        db.fill()
        schedule = db.schedule()
        print("Batch", db.batch, "for", db.day)
    # SQL is durable even if Mongo is unavailable.
    queue = flush(db.batch)
    return dict(
        batch=db.batch, day=str(db.day), calls=calls, schedule=schedule, queue=queue
    )


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live", action="store_true", help="Use Groq for detail extraction"
    )
    parser.add_argument(
        "--cases", action="store_true", help="Eight edge cases plus two controls"
    )
    parser.add_argument(
        "--interactive", action="store_true", help="Replace first call with your input"
    )
    parser.add_argument(
        "--replay", help="Retry Mongo delivery for a committed batch UUID"
    )
    args = parser.parse_args()
    if args.replay:
        print(flush(args.replay))
        return
    with tracing_context(enabled=args.live):
        report = run(CASES if args.cases else NORMAL, args.live, args.interactive)
    for row in report["schedule"]:
        print(*row.values())
    print("Human queue", report["queue"])
    Path("results").mkdir(exist_ok=True)
    name = "interactive" if args.interactive else "cases" if args.cases else "day"
    path = Path("results") / (name + ("-groq" if args.live else "-offline") + ".json")
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
