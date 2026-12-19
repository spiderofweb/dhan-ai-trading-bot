const AGENTS_URL = "https://api.skydive.com/v1/agents";
const CHAT_URL = "https://www.skydive.com/api/v1/chat/send";
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function skydiveKey() {
  const key = process.env.SKYDIVE_API_KEY;
  return typeof key === "string" ? key.trim() : "";
}

export function isUuid(value) {
  return typeof value === "string" && UUID.test(value);
}

export function publicAgent(agent) {
  if (!agent || typeof agent !== "object") return null;
  const id = typeof agent.id === "string" ? agent.id : "";
  const name = typeof agent.name === "string" ? agent.name : "";
  if (!id || !name) return null;
  return {
    id,
    name,
    description: typeof agent.description === "string" ? agent.description : "",
    model: typeof agent.model === "string" ? agent.model : "",
    url: typeof agent.url === "string" ? agent.url : null,
  };
}

function upstreamMessage(status, payload) {
  if (payload && typeof payload.error === "string" && payload.error.trim()) {
    return payload.error.trim();
  }
  if (status === 401) return "Skydive rejected this API key.";
  if (status === 403) return "This API key cannot do that.";
  if (status === 404) return "That agent was not found.";
  if (status === 429) return "Skydive rate-limited this key. Try again shortly.";
  return "Skydive could not complete that request.";
}

async function skydiveFetch(url, { method = "GET", body, timeoutMs = 20000 } = {}) {
  const key = skydiveKey();
  const response = await fetch(url, {
    method,
    headers: {
      Authorization: `Bearer ${key}`,
      Accept: "application/json",
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(timeoutMs),
    cache: "no-store",
  });

  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { error: "Skydive returned a response that was not JSON." };
    }
  }
  return { ok: response.ok, status: response.status, payload };
}

export async function listAgents() {
  const agents = [];
  let cursor = null;
  for (let page = 0; page < 3; page += 1) {
    const url = new URL(AGENTS_URL);
    url.searchParams.set("limit", "50");
    if (cursor) url.searchParams.set("cursor", cursor);
    const result = await skydiveFetch(url);
    if (!result.ok) {
      return {
        ok: false,
        status: result.status,
        error: upstreamMessage(result.status, result.payload),
        agents: [],
      };
    }
    const pageAgents = Array.isArray(result.payload?.agents) ? result.payload.agents : [];
    for (const agent of pageAgents) {
      const clean = publicAgent(agent);
      if (clean) agents.push(clean);
    }
    cursor = typeof result.payload?.nextCursor === "string" ? result.payload.nextCursor : null;
    if (!cursor) break;
  }
  return { ok: true, agents };
}

export async function getAgent(id) {
  const result = await skydiveFetch(`${AGENTS_URL}/${encodeURIComponent(id)}`);
  if (!result.ok) {
    return { ok: false, status: result.status, error: upstreamMessage(result.status, result.payload) };
  }
  const agent = publicAgent(result.payload?.agent || result.payload);
  if (!agent) {
    return { ok: false, status: 502, error: "Skydive returned an agent this app could not read." };
  }
  return { ok: true, agent };
}

function textFrom(value) {
  if (typeof value === "string" && value.trim()) return value.trim();
  if (Array.isArray(value)) {
    const parts = value.map(textFrom).filter(Boolean);
    return parts.join("\n\n");
  }
  if (value && typeof value === "object") {
    return (
      textFrom(value.reply) ||
      textFrom(value.content) ||
      textFrom(value.text) ||
      textFrom(value.message) ||
      textFrom(value.output) ||
      ""
    );
  }
  return "";
}

export function parseChatReply(payload) {
  if (!payload || typeof payload !== "object") {
    return { conversationId: null, reply: "", pending: false };
  }
  const conversationId =
    (typeof payload.conversationId === "string" && payload.conversationId) ||
    (typeof payload.conversation_id === "string" && payload.conversation_id) ||
    (typeof payload.conversation?.id === "string" && payload.conversation.id) ||
    null;
  const reply =
    textFrom(payload.reply) ||
    textFrom(payload.content) ||
    textFrom(payload.message) ||
    textFrom(payload.text) ||
    textFrom(payload.output) ||
    textFrom(payload.data) ||
    "";
  const pending = !reply && Boolean(payload.runId || payload.run_id || payload.status === "running");
  return { conversationId, reply, pending };
}

export async function sendChat({ agentId, conversationId, content }) {
  const result = await skydiveFetch(CHAT_URL, {
    method: "POST",
    timeoutMs: 110000,
    body: {
      agentId,
      conversationId: conversationId || null,
      content,
    },
  });
  if (!result.ok) {
    return { ok: false, status: result.status, error: upstreamMessage(result.status, result.payload) };
  }
  const parsed = parseChatReply(result.payload);
  if (!parsed.reply && !parsed.pending) {
    return { ok: false, status: 502, error: "The agent finished without a reply this app could read." };
  }
  return {
    ok: true,
    conversationId: parsed.conversationId,
    reply: parsed.reply || "The agent started working. Check back in a moment if the reply is still landing.",
    pending: parsed.pending,
  };
}
