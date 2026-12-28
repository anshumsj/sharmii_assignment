import json
import unittest
from pathlib import Path

from dotenv import load_dotenv
from langsmith import tracing_context
from psycopg.errors import UniqueViolation

from agents import Details, build_graph, retrieve
from fixtures import CASES, NORMAL
from main import run
from storage import Store, connect, flush


class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load_dotenv()
        cls.edges = run(CASES)
        cls.day = run(NORMAL)

    def test_eight_cases(self):
        expectations = [
            ("review", "Invalid"),
            ("retry", "No answer"),
            ("review", "away"),
            ("review", "Ambiguous"),
            ("review", "busy"),
            ("review", "Urgent"),
            ("review", "supported"),
            ("review", "suppressed"),
        ]
        for i, (action, reason) in enumerate(expectations):
            with self.subTest(case=i + 1):
                call = self.edges["calls"][i]
                self.assertEqual(call["action"], action)
                self.assertIn(reason, call["reason"])
                self.assertEqual(call["human"], action == "review")
        self.assertEqual(self.edges["calls"][6]["source"], "")
        self.assertIn("don't know", self.edges["calls"][6]["transcript"][-2])
        self.assertEqual(len(self.edges["queue"]), 7)
        self.assertEqual(self.edges["calls"][9]["details"]["slot"], "16:00")

    def test_replay_and_suppression(self):
        self.assertEqual(flush(self.edges["batch"]), self.edges["queue"])
        with connect() as c:
            db = Store(c)
            db.batch = self.edges["batch"]
            self.assertTrue(db.blocked(8))
            state = build_graph(db).invoke(dict(customer=8, key="1", text=""))
            self.assertEqual(state["transcript"], [])
            self.assertEqual(
                db.sql("SELECT count(*) FROM call_responses WHERE batch=%s").fetchone()[
                    0
                ],
                10,
            )

    def test_schedule(self):
        rows = self.day["schedule"]
        self.assertEqual(len(rows), 10)
        self.assertEqual(len({(r["technician"], r["slot"]) for r in rows}), 10)
        self.assertEqual(
            [r["customer"] for r in rows if r["status"] == "standby"], ["Arjun", "Pia"]
        )
        self.assertEqual(self.day["calls"][3]["action"], "moved")
        self.assertEqual(self.day["queue"], [])
        self.assertEqual(
            [r["customer"] for r in self.edges["schedule"] if r["status"] == "standby"],
            ["Pia"],
        )

    def test_duplicate_rejected_by_postgres(self):
        with connect() as c:
            with self.assertRaises(UniqueViolation), c.transaction():
                c.execute(
                    "UPDATE schedule SET tech=1 WHERE batch=%s AND customer=2",
                    (self.day["batch"],),
                )

    def test_rollback(self):
        with connect() as c:
            db = Store(c)
            with self.assertRaisesRegex(RuntimeError, "Injected"), c.transaction():
                db.seed()
                build_graph(db, fail=True).invoke(dict(customer=1, key="2", text=""))
            self.assertIsNone(
                db.sql("SELECT 1 FROM customers WHERE batch=%s").fetchone()
            )

    def test_faq(self):
        self.assertEqual(retrieve("How much is the inspection fee?")[0], "P1")
        self.assertEqual(retrieve("भुगतान कैसे होगा?")[0], "F2")
        self.assertFalse(retrieve("Inspection fee and total repair cost?")[0])

    def test_model_failure_and_mixed_signals(self):
        from unittest.mock import Mock

        model = Mock()
        model.invoke.side_effect = TimeoutError()
        with connect() as c:
            db = Store(c)
            db.seed()
            graph = build_graph(db, model)
            for i, text in enumerate(
                [
                    "Do not cancel",
                    "AC broken, near mall, 9 am",
                    "Burning smell. Do not call me again",
                ],
                1,
            ):
                state = graph.invoke(dict(customer=i, key="1", text=text))
                self.assertTrue(state["human"])
                self.assertEqual(db.window(i), "09:00")
            self.assertTrue(db.blocked(3))
            self.assertEqual(state["details"]["intent"], "urgent")
            c.rollback()

    def test_saved_groq_evidence(self):
        report = json.loads(Path("results/cases-groq.json").read_text(encoding="utf8"))
        for live, local in zip(report["calls"], self.edges["calls"], strict=True):
            self.assertEqual(live["reason"], local["reason"])
            if live["key"] in ("1", "3"):
                self.assertEqual(live["engine"], "Groq")
                self.assertFalse(live["error"])

    def test_samples(self):
        lines = Path("examples.jsonl").read_text(encoding="utf8").splitlines()
        self.assertEqual(len(lines), 10)
        for line in lines:
            Details.model_validate(json.loads(line)["output"])


if __name__ == "__main__":
    with tracing_context(enabled=False):
        unittest.main()
