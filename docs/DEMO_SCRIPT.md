# 3-Minute Demo Video Script — BillBridge AI

1. **0:00–0:25 (Pain & Hook):** Show a messy vendor PDF. *"Small agencies either spend hours keying PDFs into QuickBooks or pay \$50+/mo for OCR tools that silently pass bad totals."*
2. **0:25–1:10 (Live Utility & Guardrail Catch):** Drag PDF into `/` zero-login uploader → show extracted table + intentional \$100 math discrepancy caught as `TOTAL_MATH_MISMATCH` (`Needs Review`).
3. **1:10–1:45 (Exports & Dashboard):** Open `/app` → export formula-safe **QuickBooks CSV**, **Xero CSV**, and **Excel `.xlsx`** in one click. Show duplicate detection on re-upload.
4. **1:45–2:25 (FDE Depth — MCP + n8n + Evals):** Show `eval/run_eval.py` passing 100%, Claude querying `get_discrepancies` via FastMCP, and n8n sending Slack alert on mismatch.
5. **2:25–3:00 (Architecture & CTA):** Flash Mermaid diagram + cost-per-invoice math (<\$0.01/doc) + live link.
