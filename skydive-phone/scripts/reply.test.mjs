import assert from "node:assert/strict";
import test from "node:test";
import { isUuid, parseChatReply, publicAgent } from "../lib/skydive.js";

test("accepts a Skydive agent id", () => {
  assert.equal(isUuid("01900000-0000-7000-8000-000000000000"), true);
  assert.equal(isUuid("not-an-id"), false);
});

test("keeps only public agent fields", () => {
  const agent = publicAgent({
    id: "01900000-0000-7000-8000-000000000000",
    name: "Harbor",
    description: "Ops",
    model: "demo",
    url: null,
    gitUrl: "https://example.invalid/secret.git",
  });
  assert.equal(agent.name, "Harbor");
  assert.equal("gitUrl" in agent, false);
});

test("reads the documented chat reply shapes", () => {
  const parsed = parseChatReply({
    conversationId: "01900000-0000-7000-8000-000000000099",
    reply: "Done.",
  });
  assert.equal(parsed.reply, "Done.");
  assert.equal(parsed.conversationId, "01900000-0000-7000-8000-000000000099");
});

test("reads a nested message body", () => {
  const parsed = parseChatReply({
    conversation_id: "abc",
    message: { content: "On it." },
  });
  assert.equal(parsed.reply, "On it.");
  assert.equal(parsed.conversationId, "abc");
});
