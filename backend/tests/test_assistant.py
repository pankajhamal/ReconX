from datetime import datetime

from app.models import ReconciliationBatch, ReconciliationResult
from app.services import assistant
from app.services.assistant import describe_summary, explain, npr


def result(reference, category, outcome, internal=500000, provider=450000,
           internal_status="SUCCESS", provider_status="FAILED"):
    return ReconciliationResult(
        reference=reference, category=category, payment_outcome=outcome,
        internal_amount=internal, provider_amount=provider,
        amount_difference=provider - internal if internal and provider else None,
        internal_status=internal_status, provider_status=provider_status,
        transaction_date=datetime(2026, 11, 22, 17, 36))


def make_batch():
    batch = ReconciliationBatch(id=1, internal_count=2, provider_count=2)
    batch.results = [
        result("TXN-1001", "AMOUNT_MISMATCH;STATUS_MISMATCH", "NEEDS_INVESTIGATION"),
        result("TXN-1002", "MATCHED", "FAILED", 200000, 200000, "FAILED", "FAILED"),
    ]
    return batch


def test_npr():
    assert npr(500000) == "NPR 5,000.00"
    assert npr(None) == "none"


def test_explain_gives_every_reason():
    text = explain(make_batch().results[0])
    assert "NPR 5,000.00" in text and "NPR 4,500.00" in text
    assert "provider says FAILED" in text


def test_summary_text():
    text = describe_summary(assistant.summarize(make_batch()))
    assert "Matched: 1" in text
    assert "Failed payments (confirmed by both systems): 1" in text


class FakeGemini:
    """Stands in for Gemini: calls the tools it was given, like the real SDK does."""

    def __init__(self, api_key):
        self.models = self

    def generate_content(self, model, contents, config):
        tools = {tool.__name__: tool for tool in config.tools}
        details = tools["get_transaction"]("txn-1001")
        failed = tools["list_transactions"](payment_outcome="failed")
        return type("Response", (), {"text": details + "\n" + failed})


def test_ask_gives_the_tools_real_data(monkeypatch):
    monkeypatch.setattr(assistant.genai, "Client", FakeGemini)

    answer = assistant.ask(make_batch(), "Why was TXN-1001 flagged?")

    assert "TXN-1001: amount NPR 5,000.00" in answer
    assert "provider says FAILED" in answer
    assert "1 transactions found" in answer and "TXN-1002" in answer
