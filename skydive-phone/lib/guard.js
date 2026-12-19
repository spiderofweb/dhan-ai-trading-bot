import { requireIdentity } from "../cursor/identity.js";

const buckets = new Map();

const PRIVATE = {
  "cache-control": "private, no-store",
};

export function json(body, status = 200) {
  return Response.json(body, { status, headers: PRIVATE });
}

export async function requireViewer(request, { scope, limit, windowMs }) {
  const identity = await requireIdentity(request);
  if (identity instanceof Response) {
    return identity;
  }

  const now = Date.now();
  const key = `${scope}:${identity.sub}`;
  const recent = (buckets.get(key) || []).filter((time) => now - time < windowMs);
  if (recent.length >= limit) {
    return json({ error: "Too many requests. Wait a moment and try again." }, 429);
  }
  recent.push(now);
  buckets.set(key, recent);
  return identity;
}

export function viewerLabel(identity) {
  if (identity.kind === "key") return identity.name || "API key";
  return identity.name || "Signed in";
}
