"""
AI financial assistant (Google Gemini).

Gemini answers questions about one reconciliation batch. It never sees the
database: it calls the tools below, which read the real results, and then
explains what they return.
"""

from google import genai
from google.genai import types

from app.core.config import settings
from app.services.analytics import amount_at_risk, summarize

SYSTEM_PROMPT = """
You are the ReconX assistant. ReconX compares a company's internal payment
records with its payment provider's report and finds discrepancies.

You only answer questions about ReconX reconciliation results: transactions,
categories, payment outcomes, discrepancies and amounts. If a question is not
about ReconX, reply exactly:
"I can only answer questions about ReconX reconciliation results."

Always use the tools to get numbers. Never invent or guess numbers.
All amounts are in NPR.

Categories:
- MATCHED: both systems agree.
- PENDING: both systems agree the payment is not final yet.
- AMOUNT_MISMATCH: the amounts differ.
- STATUS_MISMATCH: the statuses differ, e.g. internal SUCCESS but provider FAILED.
- CURRENCY_MISMATCH: the currencies differ.
- DUPLICATE: the provider reported the payment more than once.
- MISSING_PROVIDER: our system has the payment, the provider has no record.
- MISSING_INTERNAL: the provider has the payment, our system has no record.
A transaction can have several categories, joined by ";".

Payment outcomes:
- SUCCESS or FAILED: both systems agree on the final result.
- PENDING: not final yet.
- NEEDS_INVESTIGATION: the two systems disagree.
A MATCHED payment can still be FAILED: the records agree, but the payment failed.

Answer in a few short sentences, for a finance reader.
"""


# --- Turning results into short, clear text for the model ---

def npr(paisa):
    """500000 -> 'NPR 5,000.00' (amounts are stored in paisa)."""
    if paisa is None:
        return "none"
    return f"NPR {paisa / 100:,.2f}"


def explain(result):
    """One sentence on why a transaction got its category."""
    category = result.category
    reasons = []

    if category == "MATCHED":
        reasons.append(f"Both systems agree on the amount and status {result.internal_status}.")
    if category == "PENDING":
        reasons.append("Both systems agree, but the payment is still PENDING.")
    if "MISSING_PROVIDER" in category:
        reasons.append("Our system recorded it, but the provider has no record of it.")
    if "MISSING_INTERNAL" in category:
        reasons.append("The provider processed it, but our system has no record of it.")
    if "DUPLICATE" in category:
        reasons.append("The provider reported this payment more than once.")
    if "AMOUNT_MISMATCH" in category:
        reasons.append(f"Internal amount is {npr(result.internal_amount)} but the provider "
                       f"reported {npr(result.provider_amount)} "
                       f"(difference {npr(result.amount_difference)}).")
    if "CURRENCY_MISMATCH" in category:
        reasons.append("The currency in the provider report is different.")
    if "STATUS_MISMATCH" in category:
        reasons.append(f"Internal status is {result.internal_status} "
                       f"but the provider says {result.provider_status}.")

    return " ".join(reasons)


def describe_transaction(result):
    amount = result.internal_amount or result.provider_amount
    date = result.transaction_date.date() if result.transaction_date else "unknown"
    return (f"{result.reference}: amount {npr(amount)}, category {result.category}, "
            f"payment outcome {result.payment_outcome}, date {date}. {explain(result)}")


def describe_summary(summary):
    lines = [
        f"Internal transactions: {summary['internal_transactions']}",
        f"Provider transactions: {summary['provider_transactions']}",
        f"Matched: {summary['matched']}",
        f"Pending: {summary['pending']}",
        f"Discrepancies: {summary['discrepancies']}",
        f"Failed payments (confirmed by both systems): {summary['failed_payments']}",
        f"Total amount at risk: {npr(summary['total_amount_at_risk'])}",
        "Discrepancy categories (count, amount at risk), biggest impact first:",
    ]
    by_impact = sorted(summary["by_category"].items(),
                       key=lambda item: item[1]["amount_at_risk"], reverse=True)
    for name, entry in by_impact:
        lines.append(f"- {name}: {entry['count']}, {npr(entry['amount_at_risk'])}")
    lines.append("Payment outcomes: " + ", ".join(
        f"{name} {count}" for name, count in summary["by_payment_outcome"].items()))
    return "\n".join(lines)


# --- Answering a question ---

def ask(batch, question):
    """Answer one question about a batch. Returns the answer text."""

    def get_batch_summary() -> str:
        """Get the totals for the reconciliation: matched, pending, discrepancies,
        failed payments, amount at risk per discrepancy category, and payment outcomes."""
        return describe_summary(summarize(batch))

    def get_transaction(reference: str) -> str:
        """Get the details of one transaction and why it was flagged.

        Args:
            reference: The transaction reference, for example TXN-1005.
        """
        for result in batch.results:
            if result.reference == reference.strip().upper():
                return describe_transaction(result)
        return f"No transaction with reference {reference} was found."

    def list_transactions(category: str = "", payment_outcome: str = "") -> str:
        """List the transactions with a category and/or payment outcome, largest amounts at risk first.

        Args:
            category: One category, for example AMOUNT_MISMATCH. Empty for all.
            payment_outcome: SUCCESS, FAILED, PENDING or NEEDS_INVESTIGATION. Empty for all.
        """
        category, payment_outcome = category.strip().upper(), payment_outcome.strip().upper()
        matches = [
            r for r in batch.results
            if (not category or category in r.category.split(";"))
            and (not payment_outcome or r.payment_outcome == payment_outcome)
        ]
        matches.sort(key=amount_at_risk, reverse=True)
        lines = [f"{len(matches)} transactions found. The largest ones:"]
        lines += [describe_transaction(r) for r in matches[:5]]
        return "\n".join(lines)

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            # The SDK calls these functions itself whenever Gemini asks for them.
            tools=[get_batch_summary, get_transaction, list_transactions],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=5),
        ),
    )
    return response.text or "Sorry, I could not find an answer to that question."
