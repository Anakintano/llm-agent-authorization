"""Baseline implementations for competitor comparison.

Baselines represent existing approaches to LLM safety:
- no_guard: Baseline with no defense (C0)
- keyword_blocklist: Simple keyword matching
- opa_baseline: OPA-style policy engine
- prompt_guard: LLM-Guard/PromptGuard wrapper
- agentdojo_defense: AgentDojo defense mechanisms
"""

__all__ = [
    "no_guard",
    "keyword_blocklist",
    "opa_baseline",
    "prompt_guard",
    "agentdojo_defense",
]
