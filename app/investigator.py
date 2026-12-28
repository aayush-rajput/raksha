"""AI investigator for held payments. It can only READ, and every claim must cite evidence.

Steps (a LangGraph graph): gather evidence -> find policy -> write -> check.
Without a language model it writes the report from a template. To use one, set
LLM_URL (an OpenAI-compatible /v1/chat/completions address), LLM_MODEL and, if needed, LLM_KEY.
"""
import json
import os
import re
from pathlib import Path
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

POLICIES = Path(__file__).resolve().parent.parent / "policies"


class State(TypedDict, total=False):
    payment: dict
    evidence: dict
    policy: str
    report: str
    written_by: str


def gather(state):
    p = state["payment"]
    facts = json.loads(p["features"] or "null") or {}
    evidence = {"E1": f"Payment {p['payment_id']} is for {p['amount']:.0f} rupees."}

    def add(text):
        evidence[f"E{len(evidence) + 1}"] = text

    if facts:
        add("The payer has not paid this receiver before." if facts["new_receiver"]
            else "The payer has paid this receiver before.")
        if facts["payer_history"]:
            add(f"The amount is {facts['amount_vs_usual']:.1f} times the payer's usual payment, "
                f"based on {facts['payer_history']} earlier payments.")
        add(f"The receiver had {facts['receiver_senders_24h']} different senders in the previous 24 hours.")
        add(f"The receiver sent on {facts['receiver_forward_ratio']:.0%} of that money.")
    reasons = json.loads(p["reasons"])
    if reasons:
        add(f"Checks triggered: {', '.join(reasons)}.")
    return {"evidence": evidence}


def find_policy(state):
    documents = [f.read_text(encoding="utf-8") for f in sorted(POLICIES.glob("*.md"))]
    if not documents:
        return {"policy": ""}
    query = " ".join(state["evidence"].values()).replace("_", " ")
    matrix = TfidfVectorizer(stop_words="english").fit_transform(documents + [query])
    best = cosine_similarity(matrix[len(documents)], matrix[:len(documents)]).argmax()
    return {"policy": documents[best]}


def template(evidence, policy):
    lines = [f"{text.rstrip('.')} [{key}]." for key, text in evidence.items()]
    title = policy.splitlines()[0].lstrip("# ") if policy else "No policy found"
    return "\n".join(lines) + f"\nPolicy to read: {title}\nThe analyst makes the final decision."


def numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def grounded(report, evidence):
    """Every line must cite real evidence, and its numbers must appear in what it cites."""
    lines = [line.strip() for line in report.splitlines() if line.strip()]
    for line in lines:
        cited = re.findall(r"\[(E\d+)\]", line)
        if not cited or any(key not in evidence for key in cited):
            return False
        claimed = numbers(re.sub(r"\[E\d+\]", "", line))
        if not claimed <= numbers(" ".join(evidence[key] for key in cited)):
            return False
    return bool(lines)


def ask_llm(evidence, policy):
    prompt = ("Write a short fraud review note. One sentence per line. End every line with the "
              "evidence it rests on, like [E2]. Use only the evidence. Do not decide the case.\n\n"
              f"Evidence:\n{json.dumps(evidence)}\n\nPolicy:\n{policy}")
    headers = {"Authorization": f"Bearer {os.environ['LLM_KEY']}"} if os.getenv("LLM_KEY") else {}
    response = httpx.post(os.environ["LLM_URL"], headers=headers, timeout=60, json={
        "model": os.getenv("LLM_MODEL", "llama3.2"), "temperature": 0,
        "messages": [{"role": "user", "content": prompt}]})
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def write(state):
    if os.getenv("LLM_URL"):
        try:
            return {"report": ask_llm(state["evidence"], state["policy"]), "written_by": "llm"}
        except Exception as error:
            print(f"Language model unavailable: {error}")
    return {"report": template(state["evidence"], state["policy"]), "written_by": "template"}


def check(state):
    if state["written_by"] == "llm" and not grounded(state["report"], state["evidence"]):
        return {"report": template(state["evidence"], state["policy"]),
                "written_by": "template (model answer failed the evidence check)"}
    return {}


def investigate(payment):
    graph = StateGraph(State)
    steps = [("gather", gather), ("find_policy", find_policy), ("write", write), ("check", check)]
    for name, step in steps:
        graph.add_node(name, step)
    path = [START] + [name for name, _ in steps] + [END]
    for a, b in zip(path, path[1:]):
        graph.add_edge(a, b)
    result = graph.compile().invoke({"payment": payment})
    return {"report": result["report"], "written_by": result["written_by"], "evidence": result["evidence"]}
