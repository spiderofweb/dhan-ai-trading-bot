export const SAMPLE_AGENTS = [
  {
    id: "01900000-0000-7000-8000-000000000001",
    name: "Harbor",
    description: "Keeps the week moving: calendar, follow-ups, and short status notes.",
    model: "sample",
    url: null,
  },
  {
    id: "01900000-0000-7000-8000-000000000002",
    name: "Lumen",
    description: "Reads what you send, pulls out the decision, and writes the reply.",
    model: "sample",
    url: null,
  },
  {
    id: "01900000-0000-7000-8000-000000000003",
    name: "Field",
    description: "Turns a messy note into a checklist you can act on from your phone.",
    model: "sample",
    url: null,
  },
];

export function sampleReply(agent, content) {
  const text = content.trim();
  const lower = text.toLowerCase();
  if (lower.includes("calendar") || lower.includes("tomorrow")) {
    return `${agent.name} here. Sample mode is on, so this is not your real calendar. Once a Skydive key is connected, I can check the actual day and draft the follow-up.`;
  }
  if (lower.includes("summar") || lower.includes("note")) {
    return `Here is a sample read of “${text.slice(0, 140)}”:\n\n1. The ask is clear enough to start.\n2. One owner and one next step would make it finishable.\n3. I would confirm the deadline before sending anything.`;
  }
  return `${agent.name} received: “${text.slice(0, 220)}”\n\nThis reply is sample data. Add your Skydive API key and I will answer from your real agent, with its memory and tools.`;
}
