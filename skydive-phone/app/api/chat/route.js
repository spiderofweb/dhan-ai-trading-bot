import { json, requireViewer } from "../../../lib/guard.js";
import { SAMPLE_AGENTS, sampleReply } from "../../../lib/sample.js";
import { getAgent, isUuid, sendChat, skydiveKey } from "../../../lib/skydive.js";

export const dynamic = "force-dynamic";
export const maxDuration = 120;

const MAX_CONTENT = 4000;

export async function POST(request) {
  const identity = await requireViewer(request, { scope: "chat", limit: 40, windowMs: 10 * 60 * 1000 });
  if (identity instanceof Response) return identity;

  let body;
  try {
    body = await request.json();
  } catch {
    return json({ error: "Send a JSON message." }, 400);
  }

  const agentId = typeof body?.agentId === "string" ? body.agentId.trim() : "";
  const content = typeof body?.content === "string" ? body.content.trim() : "";
  const conversationId =
    body?.conversationId == null || body.conversationId === ""
      ? null
      : typeof body.conversationId === "string"
        ? body.conversationId.trim()
        : "";

  if (!isUuid(agentId)) return json({ error: "Choose an agent first." }, 400);
  if (!content) return json({ error: "Write a message first." }, 400);
  if (content.length > MAX_CONTENT) return json({ error: "Keep the message under 4,000 characters." }, 400);
  if (conversationId !== null && (conversationId.length < 8 || conversationId.length > 80)) {
    return json({ error: "That conversation id is not valid." }, 400);
  }

  if (!skydiveKey()) {
    const agent = SAMPLE_AGENTS.find((item) => item.id === agentId);
    if (!agent) return json({ error: "That sample agent was not found." }, 404);
    return json({
      mode: "sample",
      conversationId: conversationId || `sample-${agentId.slice(-4)}-${Date.now()}`,
      reply: sampleReply(agent, content),
    });
  }

  if (!conversationId) {
    const known = await getAgent(agentId);
    if (!known.ok && known.status === 404) {
      return json({ error: "That agent was not found." }, 404);
    }
  }

  const result = await sendChat({ agentId, conversationId, content });
  if (!result.ok) {
    const status = [401, 403, 404, 429].includes(result.status) ? result.status : 502;
    return json({ error: result.error }, status);
  }
  return json({
    mode: "live",
    conversationId: result.conversationId,
    reply: result.reply,
    pending: result.pending,
  });
}
