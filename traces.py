"""Capture two mock calls. Sharing requires an explicit --share flag."""

import argparse
import os
import time
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, tracing_context

from agents import build_graph, model_chain
from fixtures import CASES
from storage import Store, connect, flush


def capture(fail, chain):
    run_id = uuid4()
    label = "Scheduling outage (injected)" if fail else "Hindi confirmation"
    with connect() as conn:
        db = Store(conn)
        db.seed()
        graph = build_graph(db, chain, fail)
        i = 9 if fail else 10
        key, text = CASES[i - 1]
        try:
            state = graph.invoke(
                dict(customer=i, key=key, text=text),
                config={"run_id": run_id, "run_name": label},
            )
        except RuntimeError as exc:
            if not fail or str(exc) != "Injected scheduling outage before write":
                raise
            conn.rollback()
            assert not db.sql("SELECT 1 FROM customers WHERE batch=%s").fetchone()
        else:
            assert (
                not fail
                and state["action"] == "confirmed"
                and state["engine"] == "Groq"
            )
            db.enqueue(state)
    if not fail:
        flush(db.batch)
    return label, run_id


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--share", action="store_true")
    args = parser.parse_args()
    client = Client()
    with tracing_context(
        enabled=True, project_name=os.environ["LANGSMITH_PROJECT"], client=client
    ):
        chain = model_chain()
        runs = [capture(False, chain), capture(True, chain)]
    wait_for_all_tracers()
    client.flush()
    links = []
    for index, (label, uid) in enumerate(runs):
        print(label, uid, flush=True)
        for attempt in range(12):
            try:
                run = client.read_run(uid)
                if run.end_time:
                    break
            except Exception:
                if attempt == 11:
                    raise
            time.sleep(1)
        assert run.end_time and bool(run.error) == bool(index)
        if args.share:
            url = client.share_run(uid)
            print(url)
            links.append(f"- [{label}]({url})")
    if links:
        Path("TRACES.md").write_text(
            "# LangSmith runs\n\n"
            + "\n".join(links)
            + "\n\nThe second run injects a scheduling exception after keypad input. "
            "The script verifies that the transaction rolls back. A human referral is a normal outcome, not an exception.\n"
        )
