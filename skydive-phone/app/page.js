"use client";

import { useEffect, useMemo, useRef, useState } from "react";

const STORE = "skydive-phone-threads-v1";

function loadThreads() {
  try {
    return JSON.parse(localStorage.getItem(STORE) || "{}");
  } catch {
    return {};
  }
}

function saveThreads(threads) {
  localStorage.setItem(STORE, JSON.stringify(threads));
}

export default function HomePage() {
  const [status, setStatus] = useState(null);
  const [agents, setAgents] = useState([]);
  const [needsAgentId, setNeedsAgentId] = useState(false);
  const [agentIdInput, setAgentIdInput] = useState("");
  const [active, setActive] = useState(null);
  const [threads, setThreads] = useState({});
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [standalone, setStandalone] = useState(true);
  const endRef = useRef(null);
  const threadsRef = useRef(threads);

  const thread = active ? threads[active.id] : null;

  useEffect(() => {
    threadsRef.current = threads;
  }, [threads]);

  useEffect(() => {
    setThreads(loadThreads());
    setStandalone(window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true);
    Promise.all([
      fetch("/api/status").then((res) => res.json()),
      fetch("/api/agents").then(async (res) => ({ ok: res.ok, body: await res.json() })),
    ])
      .then(([nextStatus, agentResult]) => {
        setStatus(nextStatus);
        setAgents(agentResult.body.agents || []);
        setNeedsAgentId(Boolean(agentResult.body.needsAgentId) || (!agentResult.ok && agentResult.body.error));
        if (!agentResult.ok && agentResult.body.error) setError(agentResult.body.error);
      })
      .catch(() => setError("Could not reach the app server."));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [thread?.messages?.length, busy]);

  const subtitle = useMemo(() => {
    if (!status) return "Opening your agents";
    if (status.mode === "sample") return "Sample agents until a key is added";
    return "Your Skydive agents";
  }, [status]);

  function openAgent(agent) {
    setError("");
    setDraft("");
    setActive(agent);
    setThreads((current) => {
      if (current[agent.id]) return current;
      const next = {
        ...current,
        [agent.id]: { conversationId: null, messages: [] },
      };
      saveThreads(next);
      return next;
    });
  }

  async function addAgent(event) {
    event.preventDefault();
    const id = agentIdInput.trim();
    setError("");
    const response = await fetch(`/api/agents/${encodeURIComponent(id)}`);
    const body = await response.json();
    if (!response.ok) {
      setError(body.error || "Could not open that agent.");
      return;
    }
    setAgents((current) => (current.some((agent) => agent.id === body.agent.id) ? current : [body.agent, ...current]));
    setAgentIdInput("");
    openAgent(body.agent);
  }

  function newChat() {
    if (!active) return;
    setThreads((current) => {
      const next = { ...current, [active.id]: { conversationId: null, messages: [] } };
      saveThreads(next);
      return next;
    });
  }

  async function send(event) {
    event.preventDefault();
    const content = draft.trim();
    if (!active || !content || busy) return;
    setBusy(true);
    setError("");
    setDraft("");
    const pendingId = `local-${Date.now()}`;
    setThreads((current) => {
      const existing = current[active.id] || { conversationId: null, messages: [] };
      const next = {
        ...current,
        [active.id]: {
          ...existing,
          messages: [...existing.messages, { id: pendingId, role: "user", text: content }],
        },
      };
      saveThreads(next);
      return next;
    });

    try {
      const conversationId = threadsRef.current[active.id]?.conversationId || null;
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agentId: active.id, conversationId, content }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error || "The agent did not reply.");
      setThreads((current) => {
        const existing = current[active.id] || { conversationId: null, messages: [] };
        const next = {
          ...current,
          [active.id]: {
            conversationId: body.conversationId || existing.conversationId,
            messages: [...existing.messages, { id: `agent-${Date.now()}`, role: "agent", text: body.reply }],
          },
        };
        saveThreads(next);
        return next;
      });
    } catch (err) {
      setError(err.message || "The agent did not reply.");
    } finally {
      setBusy(false);
    }
  }

  if (active) {
    return (
      <div className="app">
        <header className="top">
          <button className="back" type="button" onClick={() => { setError(""); setActive(null); }} aria-label="Back to agents">
            ‹
          </button>
          <div className="brand">
            <h1>{active.name}</h1>
            <p>{active.description || "Skydive agent"}</p>
          </div>
          <button className="icon-btn new" type="button" onClick={newChat} aria-label="New conversation">
            New
          </button>
        </header>
        <main className="main">
          {status?.mode === "sample" ? (
            <div className="banner">Sample mode. Replies are placeholders until a Skydive API key is connected.</div>
          ) : null}
          <div className="thread">
            {(thread?.messages || []).length === 0 ? (
              <p className="empty">Ask {active.name} to do something. Short requests work well from a phone.</p>
            ) : null}
            {(thread?.messages || []).map((message) => (
              <div key={message.id} className={`bubble ${message.role}`}>
                {message.text}
              </div>
            ))}
            {busy ? <div className="bubble agent pending">Working…</div> : null}
            <div ref={endRef} />
          </div>
          {error ? <p className="error">{error}</p> : null}
        </main>
        <form className="composer" onSubmit={send}>
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={`Message ${active.name}`}
            rows={1}
            enterKeyHint="send"
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                send(event);
              }
            }}
          />
          <button className="send" type="submit" disabled={busy || !draft.trim()}>
            Send
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <h1>Skydive</h1>
          <p>{subtitle}</p>
        </div>
      </header>
      <main className="main">
        {status?.mode === "sample" ? (
          <div className="banner">
            This preview is using sample agents. Connect a Skydive API key to talk to your real agents from this phone.
          </div>
        ) : null}
        {error ? <p className="error">{error}</p> : null}
        {agents.map((agent) => (
          <button key={agent.id} className="agent" type="button" onClick={() => openAgent(agent)}>
            <strong>{agent.name}</strong>
            <span>{agent.description || agent.model || "Open conversation"}</span>
          </button>
        ))}
        {agents.length === 0 && !error ? <p className="empty">No agents yet. Add one by id if this key cannot list them.</p> : null}
        <form className="add" onSubmit={addAgent}>
          <label htmlFor="agent-id">
            {needsAgentId ? "This key is tied to one agent. Paste its id." : "Open an agent by id"}
          </label>
          <div className="add-row">
            <input
              id="agent-id"
              value={agentIdInput}
              onChange={(event) => setAgentIdInput(event.target.value)}
              placeholder="Agent id"
              autoCapitalize="off"
              autoCorrect="off"
              spellCheck="false"
            />
            <button type="submit">Open</button>
          </div>
        </form>
        {!standalone ? (
          <p className="install">
            On iPhone, open this page in Safari, tap Share, then Add to Home Screen. It launches full screen like an app.
          </p>
        ) : null}
        {status?.viewer ? <p className="meta">Signed in as {status.viewer}</p> : null}
      </main>
    </div>
  );
}
