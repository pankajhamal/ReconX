import { useState } from "react";
import { askAssistant } from "../api";

const EXAMPLES = [
  "How many transactions failed?",
  "Which discrepancy category has the highest financial impact?",
  "Why was TXN-1001 flagged?",
  "Summarize the reconciliation results.",
];

// Ask the AI assistant one question about the selected batch.
export default function Assistant({ batchId }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleAsk(text) {
    setQuestion(text);
    setAnswer("");
    setError("");
    setBusy(true);
    try {
      const result = await askAssistant(batchId, text);
      setAnswer(result.answer);
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <section className="panel">
      <h2>3. Ask the assistant</h2>

      <form
        className="ask-row"
        onSubmit={(e) => {
          e.preventDefault();
          if (question.trim()) handleAsk(question);
        }}
      >
        <input
          placeholder="Ask about this batch, e.g. Why was TXN-1005 flagged?"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" disabled={busy}>
          {busy ? "Thinking..." : "Ask"}
        </button>
      </form>

      <div className="examples">
        {EXAMPLES.map((example) => (
          <button key={example} className="example" disabled={busy} onClick={() => handleAsk(example)}>
            {example}
          </button>
        ))}
      </div>

      {answer && <p className="answer">{answer}</p>}
      {error && <p className="error">{error}</p>}
    </section>
  );
}
