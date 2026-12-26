# ADR-003: Deterministic Guardrails + Retry-on-Mismatch Over Pure LLM Prompts

- **Status:** Accepted
- **Decision:** Never return raw LLM invoice outputs directly to exports. Every parsed JSON passes strict Pydantic v2 typing, arithmetic checks (`qty × price`, subtotal sum, `subtotal + tax - discount == total`), date sanity, tax-ID regex/checksum, and duplicate checks. Math errors trigger 1 targeted retry pass with explicit correction hints.
- **Rationale:** Accounting errors destroy customer trust immediately. Deterministic checks guarantee 100% catch rate on arithmetic/date inconsistencies regardless of model version drift, and give FDE buyers measurable confidence rather than "prompt hope."
