
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Bot,
  BrainCircuit,
  Send,
  Square,
  Trash2,
  Wifi,
} from "lucide-react";
import "./style.css";

function App() {
  // A new session is created every time the application is opened.
  const [sessionId] = useState(() => crypto.randomUUID());

  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("checking");
  const [model, setModel] = useState("qwen3:1.7b");

  const bottom = useRef(null);
  const controller = useRef(null);

  function historyUrl() {
    return `/api/history?session_id=${encodeURIComponent(sessionId)}`;
  }

  useEffect(() => {
    // Deliberately do not restore messages from previous sessions.
    checkHealth();

    const timer = setInterval(checkHealth, 15000);

    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const element = bottom.current;

    if (element && typeof element.scrollIntoView === "function") {
      element.scrollIntoView({
        behavior: "smooth",
        block: "end",
      });
    }
  }, [messages]);

  async function checkHealth() {
    try {
      const response = await fetch("/api/health");
      const data = await response.json();

      setStatus(
        data.model_available ? "online" : "model-missing"
      );

      setModel(data.model || "Ollama");
    } catch {
      setStatus("offline");
    }
  }

  async function synchronizeHistory() {
    try {
      const response = await fetch(historyUrl());

      if (!response.ok) {
        throw new Error(`History request failed: ${response.status}`);
      }

      const savedMessages = await response.json();

      if (Array.isArray(savedMessages)) {
        setMessages(savedMessages);
      } else {
        console.error("Invalid history response:", savedMessages);
      }
    } catch (error) {
      console.error("Could not synchronize conversation:", error);
    }
  }

  async function sendMessage(e) {
    e?.preventDefault();

    const text = input.trim();

    if (!text || busy) return;

    setInput("");
    setBusy(true);

    setMessages((previous) => [
      ...previous,
      { role: "user", content: text },
      { role: "assistant", content: "" },
    ]);

    controller.current = new AbortController();

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: text,
          session_id: sessionId,
        }),
        signal: controller.current.signal,
      });

      if (!response.ok || !response.body) {
        const errorText = await response.text();
        throw new Error(
          `Backend request failed (${response.status}): ${errorText}`
        );
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      let buffer = "";
      let answer = "";

      while (true) {
        const { value, done } = await reader.read();

        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const event of events) {
          const line = event
            .split("\n")
            .find((item) => item.startsWith("data: "));

          if (!line) continue;

          const payload = line.slice(6);

          if (payload === "[DONE]") continue;

          const data = JSON.parse(payload);

          if (data.error) {
            throw new Error(data.error);
          }

          answer += data.token || "";

          setMessages((previous) => {
            const copy = [...previous];

            if (copy.length > 0) {
              copy[copy.length - 1] = {
                role: "assistant",
                content: answer,
              };
            }

            return copy;
          });
        }
      }
    } catch (error) {
      if (error.name !== "AbortError") {
        setMessages((previous) => {
          const copy = [...previous];

          if (copy.length > 0) {
            copy[copy.length - 1] = {
              role: "assistant",
              content: `I couldn't complete that request: ${error.message}`,
            };
          }

          return copy;
        });
      }
    } finally {
      setBusy(false);
      controller.current = null;

      await synchronizeHistory();
      checkHealth();
    }
  }

  async function clearHistory() {
    if (!confirm("Clear the current conversation?")) return;

    try {
      const response = await fetch(historyUrl(), {
        method: "DELETE",
      });

      if (!response.ok) {
        throw new Error("Could not clear conversation.");
      }

      setMessages([]);
    } catch (error) {
      console.error(error);
      alert(error.message);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <BrainCircuit size={23} />
          </div>

          <div>
            <div className="brand-name">MAVRICK</div>
            <div className="brand-sub">
              PERSONAL AI · LOCAL FIRST
            </div>
          </div>
        </div>

        <div className="top-actions">
          <span className={`status ${status}`}>
            <i />
            {status === "online"
              ? "OLLAMA CONNECTED"
              : status === "checking"
              ? "CONNECTING"
              : status === "model-missing"
              ? "MODEL NOT FOUND"
              : "OFFLINE"}
          </span>

          <button
            className="icon-btn"
            title="Clear conversation"
            onClick={clearHistory}
          >
            <Trash2 size={17} />
          </button>
        </div>
      </header>

      <section className="chat">
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-orb">
              <Bot size={42} />
            </div>

            <h1>What shall we work on?</h1>

            <p>
              I'm MAVRICK. This is a new conversation.
            </p>

            <div className="notice">
              Currently connected to {model}.
              Long-term memory is independent of conversation history.
            </div>
          </div>
        ) : (
          <div className="message-list">
            {messages.map((message, index) => (
              <article
                className={`message ${message.role}`}
                key={index}
              >
                <div className="avatar">
                  {message.role === "assistant" ? (
                    <BrainCircuit size={17} />
                  ) : (
                    "YOU"
                  )}
                </div>

                <div className="bubble">
                  <div className="speaker">
                    {message.role === "assistant"
                      ? "MAVRICK"
                      : "YOU"}
                  </div>

                  <div className="content">
  {message.content ? (
    message.content
  ) : busy && index === messages.length - 1 ? (
    <span className="typing">
      Thinking
      <span>.</span>
      <span>.</span>
      <span>.</span>
    </span>
  ) : null}
</div>
                </div>
              </article>
            ))}

            <div ref={bottom} />
          </div>
        )}
      </section>

      <form className="composer" onSubmit={sendMessage}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              sendMessage();
            }
          }}
          placeholder="Message MAVRICK..."
          rows="1"
          disabled={busy}
        />

        {busy ? (
          <button
            className="send-btn stop"
            type="button"
            onClick={() => controller.current?.abort()}
          >
            <Square size={17} />
          </button>
        ) : (
          <button
            className="send-btn"
            type="submit"
            disabled={!input.trim()}
          >
            <Send size={18} />
          </button>
        )}
      </form>

      <footer>
        <span>
          <Wifi size={13} /> LOCAL WORKSPACE
        </span>
        <span>MODEL: {model}</span>
        <span>MEMORY: LONG-TERM CONTEXT</span>
      </footer>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
