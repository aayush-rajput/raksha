# Raksha: a scam shield for UPI-style payments

Many scam victims send the money themselves after being tricked. Raksha checks a
payment **before the money moves**, warns the payer and brings in someone they trust.

This is a demonstration on **simulated data**. It is not a real payment app.

## Progress
- [x] Day 1: scam scenarios and payment simulator

## Run
    pip install -r requirements.txt
    python -m app.simulator
    pytest -q
