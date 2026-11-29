"""Endpoint for asking the AI assistant about a reconciliation batch."""

from fastapi import APIRouter, Depends, HTTPException
from google.genai import errors
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import ReconciliationBatch
from app.services import assistant

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Question(BaseModel):
    batch_id: int
    question: str


@router.post("/ask")
def ask(body: Question, db: Session = Depends(get_db)):
    if not settings.gemini_api_key:
        raise HTTPException(503, "The AI assistant is not configured: set GEMINI_API_KEY in .env")
    if not body.question.strip():
        raise HTTPException(400, "Please type a question")

    batch = db.get(ReconciliationBatch, body.batch_id)
    if batch is None:
        raise HTTPException(404, f"Batch {body.batch_id} not found")

    try:
        return {"answer": assistant.ask(batch, body.question)}
    except errors.ClientError as error:
        if error.code == 429:
            raise HTTPException(503, "The AI assistant is busy (rate limit). Try again in a minute.")
        raise HTTPException(503, f"The AI service rejected the request: {error.message}")
    except errors.APIError:
        raise HTTPException(502, "The AI service is not available. Please try again.")
