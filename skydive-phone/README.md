# Skydive for iPhone

A phone-sized web app for talking to Skydive agents. Open it in Safari and add it to the Home Screen.

## What it needs

`SKYDIVE_API_KEY` is a Skydive API key from [skydive.com/settings/account](https://www.skydive.com/settings/account). The key stays on the server. Without it, the app shows sample agents and sample replies.

Account-level keys can list agents. An agent-bound key can open one agent by id.

## Run

```bash
npm install
npm run dev
```

The dev server listens on `http://127.0.0.1:43123`.
