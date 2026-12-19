import { json, requireViewer } from "../../../../lib/guard.js";
import { SAMPLE_AGENTS } from "../../../../lib/sample.js";
import { getAgent, isUuid, skydiveKey } from "../../../../lib/skydive.js";

export const dynamic = "force-dynamic";

export async function GET(request, { params }) {
  const identity = await requireViewer(request, { scope: "agent", limit: 60, windowMs: 10 * 60 * 1000 });
  if (identity instanceof Response) return identity;

  const { id } = await params;
  if (!isUuid(id)) return json({ error: "Enter a valid agent id." }, 400);

  if (!skydiveKey()) {
    const agent = SAMPLE_AGENTS.find((item) => item.id === id);
    if (!agent) return json({ error: "That sample agent was not found." }, 404);
    return json({ mode: "sample", agent });
  }

  const result = await getAgent(id);
  if (!result.ok) {
    return json({ error: result.error }, result.status === 404 ? 404 : 502);
  }
  return json({ mode: "live", agent: result.agent });
}
