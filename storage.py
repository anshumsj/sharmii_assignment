import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
from pymongo import MongoClient

from fixtures import NAMES, SLOTS, TECHS, WAIT


class Store:
    def __init__(self, conn):
        self.conn = conn
        self.batch = str(uuid4())
        self.day = datetime.now(
            timezone(timedelta(hours=5, minutes=30))
        ).date() + timedelta(days=1)

    def sql(self, query, *args):
        return self.conn.execute(query, (self.batch, *args))

    def seed(self):
        self.conn.execute(Path("schema.sql").read_text())
        for i, name in enumerate(TECHS, 1):
            self.sql("INSERT INTO technicians VALUES (%s,%s,%s)", i, name)
        for i, name in enumerate(NAMES, 1):
            self.sql("INSERT INTO customers(batch,id,name) VALUES (%s,%s,%s)", i, name)
            if i <= 10:
                tech, slot = (i - 1) % 3 + 1, SLOTS[(i - 1) // 3]
                self.sql(
                    "INSERT INTO visits VALUES (%s,%s,%s,%s,%s)",
                    i,
                    self.day,
                    tech,
                    slot,
                )
                self.sql(
                    "INSERT INTO schedule VALUES (%s,%s,%s,%s,'held')", i, tech, slot
                )
            else:
                self.sql(
                    "INSERT INTO waiting_list VALUES (%s,%s,%s,%s,false)",
                    i,
                    i - 10,
                    WAIT[i - 11],
                )

    def blocked(self, i):
        return self.sql(
            "SELECT do_not_call FROM customers WHERE batch=%s AND id=%s", i
        ).fetchone()[0]

    def suppress(self, i):
        self.sql("UPDATE customers SET do_not_call=true WHERE batch=%s AND id=%s", i)

    def response(self, i, key, reply):
        self.sql("INSERT INTO call_responses VALUES (%s,%s,%s,%s)", i, key, reply)

    def log(self, i, action, reason):
        self.sql("INSERT INTO decisions VALUES (%s,%s,%s,%s)", i, action, reason)

    def window(self, i):
        return self.sql(
            "SELECT slot FROM schedule WHERE batch=%s AND customer=%s", i
        ).fetchone()[0]

    def release(self, i):
        self.sql("DELETE FROM schedule WHERE batch=%s AND customer=%s", i)

    def free(self, slot):
        row = self.sql(
            """SELECT id FROM technicians t WHERE batch=%s AND NOT EXISTS
            (SELECT FROM schedule s WHERE s.batch=t.batch AND s.tech=t.id AND s.slot=%s)
            ORDER BY id LIMIT 1""",
            slot,
        ).fetchone()
        return row[0] if row else None

    def reserve(self, i, slot):
        if self.window(i) == slot:
            self.sql(
                "UPDATE schedule SET status='confirmed' WHERE batch=%s AND customer=%s",
                i,
            )
        else:
            tech = self.free(slot)
            if not tech:
                return False
            self.conn.execute(
                """UPDATE schedule SET tech=%s,slot=%s,status='confirmed'
                              WHERE batch=%s AND customer=%s""",
                (tech, slot, self.batch, i),
            )
        return True

    def fill(self):
        # Only replace vacated capacity, never invent demand for unused windows.
        for slot in SLOTS:
            missing = self.conn.execute(
                """SELECT count(*) FILTER (WHERE original_slot=%s)
                - count(*) FILTER (WHERE s.slot=%s)
                FROM visits v LEFT JOIN schedule s USING(batch,customer)
                WHERE v.batch=%s""",
                (slot, slot, self.batch),
            ).fetchone()[0]
            for _ in range(max(0, missing)):
                row = self.sql(
                    """SELECT customer FROM waiting_list WHERE batch=%s
                    AND available=%s AND NOT promoted ORDER BY position LIMIT 1 FOR UPDATE""",
                    slot,
                ).fetchone()
                if not row:
                    break
                i = row[0]
                self.sql("INSERT INTO visits VALUES (%s,%s,%s,NULL,NULL)", i, self.day)
                self.sql(
                    "INSERT INTO schedule VALUES (%s,%s,%s,%s,'standby')",
                    i,
                    self.free(slot),
                    slot,
                )
                self.sql(
                    "UPDATE waiting_list SET promoted=true WHERE batch=%s AND customer=%s",
                    i,
                )
                reason = f"First eligible standby for released {slot} window."
                self.log(i, "standby", reason)
                self.enqueue(
                    dict(customer=i, action="standby", reason=reason, human=False)
                )

    def enqueue(self, state):
        self.sql(
            "INSERT INTO outbox VALUES (%s,%s,%s,false)",
            state["customer"],
            Jsonb(dict(state, batch=self.batch, day=str(self.day))),
        )

    def schedule(self):
        cur = self.conn.execute(
            Path("schedule.sql").read_text(), dict(batch=self.batch, day=self.day)
        )
        return [dict(zip([c.name for c in cur.description], row)) for row in cur]


def connect():
    return psycopg.connect(
        os.getenv("DATABASE_URL", "postgresql://dispatch@127.0.0.1:55439/postgres")
    )


def flush(batch):
    with (
        MongoClient(
            os.getenv("MONGO_URL", "mongodb://127.0.0.1:27049"),
            serverSelectionTimeoutMS=5000,
        ) as mongo,
        connect() as conn,
    ):
        docs = mongo.shramii.calls
        docs.create_index([("batch", 1), ("human", 1)])
        for i, data in conn.execute(
            "SELECT customer,document FROM outbox WHERE batch=%s AND NOT delivered",
            (batch,),
        ).fetchall():
            docs.replace_one({"_id": f"{batch}/{i}"}, data, upsert=True)
            conn.execute(
                "UPDATE outbox SET delivered=true WHERE batch=%s AND customer=%s",
                (batch, i),
            )
        return list(
            docs.find(
                {"batch": batch, "human": True}, {"_id": 0, "customer": 1, "reason": 1}
            ).sort("customer")
        )
