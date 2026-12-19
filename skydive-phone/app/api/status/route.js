import { json, requireViewer, viewerLabel } from "../../../lib/guard.js";
import { skydiveKey } from "../../../lib/skydive.js";

export const dynamic = "force-dynamic";

export async function GET(request) {
  const identity = await requireViewer(request, { scope: "status", limit: 60, windowMs: 10 * 60 * 1000 });
  if (identity instanceof Response) return identity;
  return json({
    mode: skydiveKey() ? "live" : "sample",
    viewer: viewerLabel(identity),
  });
}
