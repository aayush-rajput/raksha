# Raksha: a scam shield for UPI-style payments

Many scam victims send the money themselves after being tricked. Raksha checks a
payment **before the money moves**, warns the payer and brings in someone they trust.

This is a demonstration on **simulated data**. It is not a real payment app.

## Progress
- [x] Day 1: scam scenarios and payment simulator
- [x] Day 2: payment API, database, first rules
- [x] Day 3: live facts, risk model, fallback to rules
- [x] Day 4: warnings (English, Hindi), hold and approval, demo screen
- [x] Day 5: mule detection, AI investigator, analyst screen

## Run
    pip install -r requirements.txt
    python -m app.simulator
    python -m app.train               # trains the model and prints results
    pytest -q
    uvicorn app.api:app --reload      # demo at http://127.0.0.1:8000, API at /docs

## How a decision is made
- **Blocked:** the receiver was confirmed as a scam by an analyst.
- **Held:** the model score passes its threshold, or a strong rule fires.
- **Allowed:** otherwise. If the model is missing, the rules decide alone.

Demo trusted-person token: `trusted-demo-token` (set TRUSTED_TOKEN to change it).

## Analyst screen
Open /review and use `analyst-demo-token`. The investigator works without a language model
(template report). To use one, set `LLM_URL` and `LLM_MODEL`, for example a local Ollama server.
