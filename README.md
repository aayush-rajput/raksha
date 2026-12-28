# Raksha: a scam shield for UPI-style payments

Many scam victims send the money themselves after being tricked. Raksha checks a
payment **before the money moves**, warns the payer in English or Hindi and asks a
trusted person before releasing a risky one.

This is a demonstration on **simulated data**. It is not a real payment app.

## How it works
```
Payment -> FastAPI -> rules + live facts (memory/Redis) + LightGBM model
                        -> allowed | held | blocked
Held -> trusted person approves or rejects -> analyst reads a cited report -> verdict
Every change -> outbox table -> Redis Stream -> alert worker
```
- **Blocked:** an analyst has confirmed the receiver as a scam account.
- **Held:** the model score passes its threshold, or the mule rule fires.
- **Allowed:** otherwise. If the model is missing, the rules decide alone.

## Run it
    pip install -r requirements.txt
    python -m app.train                 # trains the model, prints results
    uvicorn app.api:app --reload
    pytest -q

Demo: http://127.0.0.1:8000  |  Analyst: /review  |  API docs: /docs
Demo tokens: `trusted-demo-token`, `analyst-demo-token` (override with TRUSTED_TOKEN, ANALYST_TOKEN).

With Docker (PostgreSQL, Redis, API, worker): `docker compose up --build`

## Results (simulated data)
| Measure | Rules only | Model |
|---|---|---|
| Recall | 50.8% | 99.2% |
| Precision | 47.4% | 60.1% |
| False alarm rate | 3.1% | 3.6% |

Load test on my Windows laptop (SQLite, 20 concurrent requests, 2,000 payments):
104 requests/sec, p50 125 ms, p99 1437 ms, 0 errors.

## Screenshot
![Hindi warning on a paused payment](docs/hindi-warning.png)

## What I would improve next
- Lower p99 latency: profile first, then limit how much history each request reads.
- Keep warning about mule accounts even for receivers paid before.

## Optional
- AI written reports: set `LLM_URL` and `LLM_MODEL` (any OpenAI-compatible server, e.g. Ollama).
- Second model that scores silently: `python -m app.train --challenger`, restart, judge cases, `python -m app.compare`.

## Known limitations
- All data is simulated, so model results say nothing about real fraud.
- Demo-level security: fixed tokens, no login for payers, and clients may set the payment time.
- Live facts are written after the database save. A crash in between can miss one entry.
- Two payments from one payer at the same instant may not see each other.
- Each request reads the whole history of a payer and receiver, which slows as it grows.
- Policy search matches words (TF-IDF), not meaning.
