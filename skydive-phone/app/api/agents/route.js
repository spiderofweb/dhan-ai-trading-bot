import { json, requireViewer } from "../../../lib/guard.js";
import { SAMPLE_AGENTS } from "../../../lib/sample.js";
import { listAgents, skydiveKey } from "../../../lib/skydive.js";

export const dynamic = "force-dynamic";

export async function GET(request) {
  const identity = await requireViewer(request, { scope: "agents", limit: 60, windowMs: 10 * 60 * 1000 });
  if (identity instanceof Response) return identity;

  if (!skydiveKey()) {
    return json({ mode: "sample", agents: SAMPLE_AGENTS });
  }

  const result = await listAgents();
  if (!result.ok) {
    return json(
      {
        mode: "live",
        agents: [],
        error: result.error,
        needsAgentId: result.status === 403,
      },
      result.status === 401 || result.status === 403 || result.status === 429 ? result.status : 502,
    );
  }
  return json({ mode: "live", agents: result.agents });
}
