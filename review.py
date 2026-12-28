"""Build a standalone, read-only viewer from saved mock run evidence."""

import json
import re
from html import escape
from pathlib import Path


def read(name):
    return json.loads(Path(f"results/{name}.json").read_text(encoding="utf8"))


day, cases, faq, doc = map(read, ["day-groq", "cases-groq", "faq", "document"])
urls = re.findall(r"https://[^)]+", Path("TRACES.md").read_text())
names = "Asha Dev Isha Jai Noor Ravi Tara Om Mira Preeti".split()


def code(data):
    return (
        "<pre>"
        + escape(
            data
            if isinstance(data, str)
            else json.dumps(data, ensure_ascii=False, indent=2)
        )
        + "</pre>"
    )


def viewer(batch):
    items = ""
    for i, s in enumerate(batch["calls"]):
        label = s["action"]
        if s.get("details", {}).get("intent") == "urgent":
            label = "urgent"
        items += f"""<button onclick="pick({i})"><span>{i + 1:02}</span> {names[i]} <em class="{label}">{label}</em></button>"""
    return f'<div class="layout"><aside>{items}</aside><div id="focus"></div></div>'


def schedule():
    rows = ""
    for tech in ["Neha", "Kabir", "Leela"]:
        rows += f'<div class="tech">{tech}</div>'
        for slot in ["09:00", "11:00", "14:00", "16:00"]:
            r = next(
                (
                    r
                    for r in day["schedule"]
                    if r["technician"] == tech and r["slot"] == slot
                ),
                None,
            )
            rows += (
                f"""<div class="cell {r["status"]}" title="{r["reason"]}">{r["customer"]}<small>{r["status"]}</small></div>"""
                if r
                else '<div class="cell muted">Open</div>'
            )
    return f"""<div class="stats"><b>10 <small>original visits</small></b><b>3 <small>technicians</small></b><b>4 <small>waiting</small></b><b>2 <small>promoted</small></b></div>
    <div class="grid"><small>TECHNICIAN</small><small>09:00</small><small>11:00</small><small>14:00</small><small>16:00</small>{rows}</div>
    <p>Jai moved to 16:00. Arjun and Pia accepted released windows by prior agreement. Hover over a booking for its reason.</p>"""


def panel(title, body):
    return f"<article><h3>{title}</h3>{body}</article>"


def pair(a, b):
    return f'<div class="pair">{a}{b}</div>'


schema = Path("schema.sql").read_text()
query = Path("schedule.sql").read_text()

tables = ""
for name, fields in re.findall(r"EXISTS (\w+) \((.*?)\n\);", schema, re.S):
    columns = re.findall(r"(\w+) (?:uuid|integer|date|text|boolean|jsonb)", fields)
    tables += f"<p><strong>{name}</strong> · {', '.join(columns)}</p>"

queue = "".join(
    f"<p><strong>{names[r['customer'] - 1]}</strong> · {r['reason']}</p>"
    for r in cases["queue"]
)
mongoquery = (
    'db.calls.find(\n  { batch: "'
    + cases["batch"]
    + '", human: true },\n  { _id: 0, customer: 1, reason: 1 }\n).sort({ customer: 1 })'
)
Path("results/handoffs.js").write_text(mongoquery + "\n")
screens = {
    "Schedule": schedule(),
    "Calls": viewer(day),
    "Edge cases": viewer(cases),
    "FAQ": pair(
        panel(
            "P1 / Visit fee",
            f"<h2>{faq['text']}</h2><blockquote>{faq['transcript'][-2]}</blockquote><p>Source · faq.json / P1</p><p>{faq['reason']}</p>",
        ),
        panel(
            "No matching passage",
            f"<h2>{cases['calls'][6]['text']}</h2><blockquote>{cases['calls'][6]['transcript'][-2]}</blockquote><p>Human review · No repair estimate in the price list.</p>",
        ),
    ),
    "PostgreSQL": pair(
        panel("Tables · schema.sql", tables),
        panel(
            "Tomorrow by technician", code(query) + code("UNIQUE (batch, tech, slot)")
        ),
    ),
    "MongoDB": pair(
        panel("Saved document · calls", code(doc)),
        panel("Human queue · 7 cases", code(mongoquery) + queue),
    ),
    "Traces": pair(
        panel(
            "01 / Successful run",
            f'<h2>Hindi confirmation</h2><p>Call → Detail → Decision</p>{code(cases["calls"][9]["details"])}<a href="{urls[0]}" target="_blank">Open LangSmith run ↗</a>',
        ),
        panel(
            "02 / Failed run",
            f'<h2>Scheduling outage</h2><p>Call → Decision → Exception</p>{code("RuntimeError\nInjected scheduling outage before write")}<p>The transaction rolled back. The test checks that no seeded customers survived.</p><a href="{urls[1]}" target="_blank">Open LangSmith run ↗</a>',
        ),
    ),
}
template = Path("review.html.in").read_text(encoding="utf8")
data = json.dumps([screens, day, cases], ensure_ascii=False).replace("<", "\\u003c")
Path("Review.html").write_text(template.replace("/*DATA*/", data), encoding="utf8")
