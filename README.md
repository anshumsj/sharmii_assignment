# Relay | Repair visit confirmation

A Hindi and English text simulation for tomorrow's appliance visits. Start with **[the three-minute demo](Demo.mp4)** or download and open **[Review.html](Review.html)** in a browser. The viewer runs locally without accounts. It replays saved Groq outputs, with every call, the actual SQL join and the MongoDB handoff query.

[Agent flow](Flow.pdf) · [One-page integration design](Integration.pdf) · [Successful and failed LangSmith runs](TRACES.md) · [10 training pairs](examples.jsonl)

## What changed in the schedule

Ten mock customers start with reserved windows across three technicians. In the [normal Groq run](results/day-groq.json), seven confirmed their original times, Jai moved from 11:00 to 16:00 and two cancelled. Arjun and Pia took two of the three released places. The other standby customers had opted into different times. The schedule ends with **10 occupied places out of 12**, including both standby bookings. All mock dates use tomorrow in India (UTC+05:30).

The [stress run](results/cases-groq.json) uses a fresh copy of the same starting inventory. It deliberately concentrates difficult calls in one batch. Seven reach a human, one awaits retry, one cancels and one confirms in Hindi. **Held** means capacity reserved and dispatch paused. Only confirmed and pre-approved standby rows are ready to dispatch.

| Case | Actual outcome | Why |
|---|---|---|
| 1 · Key 7 | Review | Invalid key saved. No inferred consent. |
| 2 · No answer | Retry pending | Preserve the original hold. |
| 3 · Confirms then says they will be away | Review | The latest statement contradicts the key. |
| 4 · Maybe after lunch | Review | No precise window to book. |
| 5 · Requests 09:00 | Review | Three occupied places. Keep the 11:00 hold. |
| 6 · Burning smell | Urgent review | Pause dispatch and flag the hazard. |
| 7 · Repair cost | Review | The FAQ has no repair quote. |
| 8 · Do not call | Suppress and review | Block a further call before greeting. Resolve without calling. |

## Run from the project root

Use Python 3.12 and Docker with Compose v2. The compose file starts two disposable, loopback-only services on ports 55439 and 27049. The credentials in the example are for this local mock setup only. Use empty dedicated databases if overriding the URLs.

```powershell
Copy-Item .env.example .env
docker compose up -d --wait
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --cases
.\.venv\Scripts\python.exe test_dispatch.py -v
```

On macOS or Linux use `cp .env.example .env`, `python3.12 -m venv .venv`, and substitute `.venv/bin/python` for the Windows executable. Stop the services with `docker compose down`. The first two runs use the real graph and both databases with a small offline parser for the supplied fixtures. No provider keys are needed for that path. [Recorded test output](results/tests.txt).

For the full model path, fill in GROQ_API_KEY and LANGSMITH_API_KEY in your local .env. Each live call uses Groq for detail extraction when appropriate and sends trace data to LangSmith. Use mock input only. The following commands assume an activated virtual environment.

```sh
python main.py --live
python main.py --live --cases
python main.py --interactive --live
python traces.py
```

Interactive mode replaces the first call. Try key 1 and “फ्रिज खराब है, स्कूल के पास, सुबह 9 बजे” or “What is the inspection fee?”. Each invocation creates a separate batch UUID. Outputs in results/ identify the engine and any extraction errors. To rebuild the read-only viewer from the saved files, run `python review.py`. The saved FAQ and Mongo document are separate evidence snapshots. The viewer uses those snapshots even after rerunning the CLI.

The trace script runs a Hindi confirmation and a controlled failure in the decision node. It checks the status returned by LangSmith and verifies rollback. Only `python traces.py --share` publishes new trace links and rewrites TRACES.md. Inspect the data before sharing.

## Implementation choices

- [agents.py](agents.py) defines typed graph state and conditional edges. The calling node records the keypad event. Confirmation and rescheduling enter the detail node. The decision node applies explicit policy. A handoff is a terminal queue entry, with the reason and human flag available to a coordinator. The simulator neither dials phones nor runs a real retry worker.
- LangChain combines a bilingual prompt with Groq structured output and a Pydantic schema. The model extracts fields. Only scheduler code can reserve capacity. Missing or ungrounded fields, provider failure and vague replies fall back to review. Rules independently check safety and consent. The offline parser expects comma-separated problem, landmark and time and covers a limited vocabulary.
- Retrieval uses unique phrase matches over [four short bilingual passages](faq.json). For this small price list a lexical lookup is auditable. In live mode the model receives the retrieved passage and must return its exact text or abstain. No match, competing hits or a changed quote lead to a human. The [₹299 inspection answer](results/faq.json) still needs visit details. A diagnostic fee cannot answer a total-cost question. Unlisted paraphrases may be escalated.
- [PostgreSQL](schema.sql) holds stable relations, consent, visits, responses, technicians, queue order and decisions. One batch represents one independent service day. The schedule primary key gives each customer one place and UNIQUE(batch, tech, slot) prevents overlapping assignments within that simulation. [schedule.sql](schedule.sql) binds the batch and tomorrow's date via psycopg. The [production design](Integration.pdf) uses a shared calendar date across workers.
- [storage.py](storage.py) starts with holds for all original customers. A move replaces its old row only after the target is available. Requests are resolved in call order, with no automatic reassignment of earlier denied moves. Standby customers have explicitly pre-approved one window. The first eligible customer in queue order fills each net vacancy up to the original count in that window.
- MongoDB keeps variable-length transcripts, optional extraction fields and agent decisions together. See a [saved document](results/document.json) and [mongosh query](results/handoffs.js) for the captured stress batch in the shramii database. Replace the sample batch ID for a new run.
- The SQL outbox commits with the schedule. Mongo writes use an upsert keyed by batch/customer. If delivery fails, run `python main.py --replay BATCH_UUID` after recovery. The mock batch uses one SQL transaction, including model calls. A crash before commit loses that batch. A real worker would persist each callback first and use short reservation transactions as shown in the design.

## Scope and reproducibility

This is a simulation with a single detail turn. Consent and holds apply within each isolated dataset. The CLI creates fresh fictional identities each run. The model, FAQ and policies can be inspected without any training. Tests exercise all eight cases, actual database constraints, missing model access, repeated delivery, opt-out enforcement, rollback, saved live results and the JSONL schema. Model text may vary across runs. The video uses synthetic narration over the saved-run viewer. AI coding tools assisted development.
