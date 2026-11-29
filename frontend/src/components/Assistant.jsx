import { useEffect, useRef, useState } from "react";
import { askAssistant } from "../api";

const EXAMPLES = [
  "Tell me about ReconX",
  "How many transactions failed?",
  "Which discrepancy category has the highest financial impact?",
  "Why was TXN-1001 flagged?",
];

// Chat button at the bottom-right that opens a chat with the AI assistant.
// Each question is answered on its own, about the selected batch.
export default function Assistant({ batchId }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]); // { from: "user" | "bot" | "error", text }
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef(null);

  // Start a new chat when another batch is selected.
  useEffect(() => {
    setMessages([]);
  }, [batchId]);

  // Keep the newest message in view.
  useEffect(() => {
    bottomRef.current?.scrollIntoView();
  }, [messages, busy, open]);

  async function send(text) {
    if (!text.trim() || busy) return;
    setQuestion("");
    setMessages((list) => [...list, { from: "user", text }]);
    setBusy(true);
    try {
      const result = await askAssistant(batchId, text);
      setMessages((list) => [...list, { from: "bot", text: result.answer }]);
    } catch (err) {
      setMessages((list) => [...list, { from: "error", text: err.message }]);
    }
    setBusy(false);
  }

  return (
    <>
      {open && (
        <div className="chat-window">
          <div className="chat-header">
            <span>ReconX Assistant · Batch #{batchId}</span>
            <button className="chat-close" onClick={() => setOpen(false)}>
              ✕
            </button>
          </div>

          <div className="chat-messages">
            {messages.length === 0 && (
              <>
                <p className="bubble bot">Hi! Ask me about ReconX or about this batch's results.</p>
                <div className="examples">
                  {EXAMPLES.map((example) => (
                    <button key={example} className="example" onClick={() => send(example)}>
                      {example}
                    </button>
                  ))}
                </div>
              </>
            )}
            {messages.map((message, i) => (
              <p key={i} className={`bubble ${message.from}`}>
                {message.text}
              </p>
            ))}
            {busy && <p className="bubble bot">Thinking...</p>}
            <div ref={bottomRef} />
          </div>

          <form
            className="chat-input"
            onSubmit={(e) => {
              e.preventDefault();
              send(question);
            }}
          >
            <input
              placeholder="Type a question..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button type="submit" disabled={busy}>
              Send
            </button>
          </form>
        </div>
      )}

      <button className="chat-button" onClick={() => setOpen(!open)} title="Ask the assistant">
        {open ? "✕" : "💬"}
      </button>
    </>
  );
}
