# Relay · Repair visit confirmation

Relay helps a repair team decide **which visits are ready for dispatch tomorrow**. It asks customers to confirm, cancel or reschedule, collects appliance details in Hindi or English, and offers released slots to people on the waiting list.

This is a **text simulation of a phone call** using mock customers. You type a keypad choice and a reply. No phone numbers, microphone or telephony account are needed.

**[Download the 3-minute demo](https://github.com/anshumsj/sharmii_assignment/raw/refs/heads/main/Demo.mp4)** · [Interactive replay](Review.html) · [Quick start](#quick-start) · [Eight test cases](#eight-test-cases) · [Design and traces](#design-and-traces)

> **Review without installing anything.** Download [Review.html](Review.html) with GitHub’s **Download raw file** button and open it in your browser. Choose **Calls → Preeti** for a Hindi confirmation or **Edge cases → Noor** for a fully booked slot. The viewer replays saved results.

## What happened to the 10 bookings?

![Technician schedule showing seven unchanged visits, Jai moved to 16:00, two standby replacements and two open slots](docs/schedule.svg)

In the [recorded Groq run](results/day-groq.json), **seven customers kept their time**, Jai moved from 11:00 to 16:00, and Ravi and Mira cancelled. That freed three places. Arjun and Pia took two of them.

Why leave an 11:00 slot open? Neither remaining customer had agreed to that time. The other empty slot, at 16:00, was never booked. Relay only fills vacancies at times customers have already accepted.

## How a call works

```mermaid
flowchart TD
    A["1 · Calling agent"] -->|Already opted out| B["Stop before greeting"]
    A -->|1 Confirm or 3 Reschedule| C["2 · Detail agent"]
    A -->|2 Cancel, invalid key or silence| D["3 · Decision agent"]
    C -->|Question| E["Retrieve a bilingual FAQ passage"]
    C -->|Visit details| D
    E --> D
    D -->|Complete and available| F["Confirm or move"]
    D -->|Cancelled| G["Release the slot"]
    D -->|No answer| H["Hold for retry"]
    D -->|Unsafe, unclear or unavailable| I["Hold for human review"]
```

[LangGraph](agents.py) routes one customer at a time. After all calls finish, the [scheduler](storage.py) fills released slots in waiting-list order. A **hold** reserves capacity while the technician stays off that visit.

### One Hindi reply, end to end

Preeti presses **1** and gives the following details.

> फ्रिज ठंडा नहीं हो रहा, मंदिर के पास, शाम 4 बजे

LangChain asks Groq to extract the problem, landmark and time into a validated JSON object.

```json
{
  "problem": "फ्रिज ठंडा नहीं हो रहा",
  "landmark": "मंदिर के पास",
  "slot": "16:00",
  "intent": "details"
}
```

The fridge is not cooling, the home is near the temple, and 16:00 matches her existing booking. The scheduler confirms the visit with Neha. [Inspect the LangSmith trace](https://smith.langchain.com/public/85a72a08-c98c-483e-b5bd-f71feaf17740/r)

## Quick start

Use **Python 3.12**, **Git** and **Docker with Compose v2**. Start Docker first. The offline demo uses LangGraph, PostgreSQL and MongoDB with a small local parser. **No API keys are required.**

### 1. Get the project

```sh
git clone https://github.com/anshumsj/sharmii_assignment.git
cd sharmii_assignment
```

### 2. Set up your environment

**Windows PowerShell**

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS or Linux**

```sh
test -f .env || cp .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Run your first call

```sh
python -m pip install -r requirements.txt
docker compose up -d --wait
python main.py --interactive
```

Enter **1**, then type `AC leaking, near City Mall, 9 am`. The first customer, Asha, should be **confirmed**. Relay simulates the other nine calls and prints the schedule and human review queue.

| To try this | Run |
|---|---|
| Simulate all ten bookings | `python main.py` |
| Replay the eight edge cases and two controls | `python main.py --cases` |
| Run the automated tests | `python test_dispatch.py -v` |
| Stop both databases when finished | `docker compose down` |

Each run creates a separate batch for tomorrow in India (UTC+05:30). Find the latest output for each mode in [results/](results/). The local databases use ports `55439` and `27049`. Use dedicated mock databases if you override the connection URLs.

<details>
<summary><strong>Use Groq and LangSmith for live extraction</strong></summary>

Keep both databases running. Set `GROQ_API_KEY` and `LANGSMITH_API_KEY` in your local `.env`. Keep that file private. Live mode sends mock text to Groq and records traces in LangSmith.

```sh
python main.py --interactive --live
python main.py --live
python main.py --cases --live
python traces.py
```

The offline parser expects comma-separated details and a limited vocabulary. Live mode accepts free text. Check the `engine` and `error` fields in the saved results if a request goes to review unexpectedly.

Run `python review.py` to rebuild the HTML viewer from the saved Groq files. The FAQ and MongoDB examples are separate snapshots. The video uses synthetic narration over the saved replay.

</details>

## Eight test cases

The [edge-case run](results/cases-groq.json) starts from a fresh schedule. Seven cases go to a person and one awaits a retry. Two additional calls check an ordinary cancellation and a successful Hindi confirmation.

| # | Customer response | What Relay does |
|---|---|---|
| 1 | Presses **7** | Records the invalid key and asks a person to verify the booking. |
| 2 | No answer | Keeps the slot on hold for a retry. |
| 3 | Confirms, then says “I will not be home” | Pauses dispatch because the reply contradicts the key. |
| 4 | “Come sometime after lunch, maybe” | Requests clarification instead of guessing a time. |
| 5 | Requests a full 09:00 slot | Preserves the original 11:00 hold and flags the conflict. |
| 6 | Reports a burning smell | Flags an urgent hazard and pauses dispatch. |
| 7 | “How much will the repair cost?” | Explains that the repair quote is unknown and refers the question. |
| 8 | “Do not call me again” | Blocks further calls in this batch and sends the booking for review. |

**[9 automated tests passed](results/tests.txt)** in the recorded run. The [test suite](test_dispatch.py) also checks duplicate bookings, model timeouts, rollback, repeat delivery, opt-out enforcement and the training examples.

### Why the agent can quote ₹299 but cannot price a repair

The [bilingual FAQ](faq.json) lists a **₹299 diagnostic visit**. Parts and repair labour need a separate quote. Retrieval looks for one matching passage. In live mode the model must quote it exactly or abstain. An ambiguous match, missing price or altered quote sends the question to a person. [See the inspection-fee response](results/faq.json)

## How the data stays consistent

```mermaid
flowchart LR
    A["Decision agent"] --> B["PostgreSQL transaction"]
    B --> C["Schedule and decision"]
    B --> D["Pending document in outbox"]
    D -->|After commit| E["MongoDB call record"]
    E -->|Human flag| F["Review queue"]
```

| Store | What it owns | Why |
|---|---|---|
| **PostgreSQL** | Customers, consent, visits, technicians, waiting list, responses and schedule | A transaction protects each move. A unique constraint prevents two bookings for the same technician and time in a batch. |
| **MongoDB** | Transcript, extracted JSON and decision log | Each call can have different fields and a different number of turns. A coordinator can inspect the whole conversation in one document. |

[SQL schema](schema.sql) · [Schedule by technician](schedule.sql) · [Saved MongoDB document](results/document.json) · [Human review query](results/handoffs.js)

If MongoDB is unavailable, PostgreSQL keeps the pending document in an **outbox**. After recovery, run `python main.py --replay BATCH_UUID` with the printed batch ID. Replaying uses the same document ID, so it does not create duplicate records.

## Design and traces

| Resource | What to inspect |
|---|---|
| [Agent flow PDF](Flow.pdf) | Conditional routes, handoff and waiting-list pass |
| [One-page integration design](Integration.pdf) | Booking APIs, telephony webhooks, database boundaries and failure handling |
| [Successful LangSmith run](https://smith.langchain.com/public/85a72a08-c98c-483e-b5bd-f71feaf17740/r) | Hindi reply through extraction and confirmation |
| [Failed LangSmith run](https://smith.langchain.com/public/9ff552b0-c72e-41dc-bd8c-a1f2dc05d0a0/r) | Deliberately injected scheduling outage. [The trace script](traces.py) verifies rollback. |
| [10 Hindi and English JSONL pairs](examples.jsonl) | Training examples matching the extraction schema. No training is required. |

**Simulation limits.** Each call has one detail turn. The retry and human review queues record work for follow-up. There is no automatic redial or live operator. The mock batch keeps one SQL transaction open across model calls. The production design persists callbacks first and uses short booking transactions against a shared calendar.

Only `python traces.py --share` publishes new public links and rewrites [TRACES.md](TRACES.md). Review the mock data before sharing. AI coding tools assisted development.
