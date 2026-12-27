# Raksha: a scam shield for UPI-style payments

Many scam victims send the money themselves after being tricked. Raksha checks a
payment **before the money moves**, warns the payer and brings in someone they trust.

This is a demonstration on **simulated data**. It is not a real payment app.

## Progress
- [x] Day 1: scam scenarios and payment simulator
- [x] Day 2: payment API, database, first rules

## Run
    pip install -r requirements.txt
    python -m app.simulator
    pytest -q
    uvicorn app.api:app --reload      # then open http://127.0.0.1:8000/docs
