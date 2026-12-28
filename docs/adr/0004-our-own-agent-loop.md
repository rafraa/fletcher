# Our own agent loop instead of an agent framework

The agent is a small loop we write ourselves: typed tools, plan → call tool → check result → retry, with step limits. It keeps every step visible and testable, and because Ollama, Gemini and Groq all accept the OpenAI-style chat API, it is provider-agnostic without a framework. We would move to a framework (PydanticAI or LangGraph) only when the loop needs parallel branches, saved state across sessions or human approval steps.
