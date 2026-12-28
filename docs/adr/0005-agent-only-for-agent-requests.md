# Use the agent only for agent requests, routed by rules

Direct requests go straight to the fine-tuned model; only agent requests (several sections, fills at given bars, edits, checks) go through the agent. Routing is done by rules, not an LLM call, so direct requests stay fast and every request avoids an extra model call. Rule accuracy is measured on a labelled set of requests, and an LLM router is the fallback if the rules route too many requests wrongly.
