# ADR-001: Python FastAPI Core vs. Java Spring Boot

- **Status:** Accepted
- **Decision:** Build the core AI extraction API, Pydantic v2 validation layer, eval harness, and FastMCP server in **Python 3.12 + FastAPI**. Keep enterprise ERP/Tally/webhook integration adapters planned as an optional **Java 21 + Spring Boot** service in Week 5.
- **Rationale:** Python owns the AI/PDF/MCP ecosystem (`pymupdf`, `fastmcp`, multimodal SDKs), letting a solo builder ship MVP #1 in 10 days. Adding a Java/Spring Boot adapter later showcases polyglot enterprise integration—a top FDE differentiator—without slowing v1 time-to-market.
- **Trade-off:** Two languages in the eventual monorepo; mitigated by strict OpenAPI contracts between services.
