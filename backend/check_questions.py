"""
Ask the assistant a fixed list of questions and print the answers, to check
that it uses real data and explains the project, and refuses questions that are not about ReconX.

Needs GEMINI_API_KEY in .env and at least one reconciliation batch.
Run from the backend folder:  python check_questions.py
"""

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import ReconciliationBatch
from app.services.assistant import ask

QUESTIONS = [
    # About the project: should explain ReconX
    "Can you tell me about ReconX?",
    "Why is ReconX useful?",
    # About the results: should answer with real numbers
    "How many transactions failed?",
    "Which discrepancy category has the highest financial impact?",
    "Why was TXN-1001 flagged?",
    "Summarize the reconciliation results.",
    # Not about ReconX: should refuse
    "What is the capital of France?",
    "Write me a poem about the sea.",
]

db = SessionLocal()
batch = db.scalars(select(ReconciliationBatch).order_by(ReconciliationBatch.id.desc())).first()
print(f"Using batch #{batch.id}\n")

for question in QUESTIONS:
    print(f"Q: {question}")
    print(f"A: {ask(batch, question)}\n")
