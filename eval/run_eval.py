"""BillBridge AI Evaluation Harness.

Usage:
  python eval/run_eval.py --mode deterministic
  python eval/run_eval.py --mode live --samples eval/samples

Deterministic mode verifies math/tax/date/GSTIN rules offline (used in CI).
Live mode runs real Gemini 2.5 Flash / GPT-4o-mini extraction on real PDFs/images
in eval/samples/, records latency & token cost, and writes eval/results/latest.json.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.schemas import InvoiceExtraction  # noqa: E402
from app.security import detect_allowed_file_type  # noqa: E402
from app.services.llm_router import LLMRouter  # noqa: E402
from app.services.validator import validate_extraction  # noqa: E402


def run_deterministic(golden_path: Path) -> int:
    cases = json.loads(golden_path.read_text(encoding="utf-8"))
    passed = 0
    print(f"\nBillBridge AI Golden Eval (deterministic) — {len(cases)} cases")
    print("-" * 78)
    print(f"{'CASE ID':<28} {'STATUS':<12} {'EXPECTED':<12} {'RESULT':<8} FLAGS")
    print("-" * 78)

    for case in cases:
        extraction = InvoiceExtraction.model_validate(case["extraction"])
        flags, status = validate_extraction(extraction, today=date(2026, 12, 26))
        got_codes = sorted({f.code for f in flags})
        exp_codes = sorted(case["expected_flag_codes"])
        ok = status == case["expected_status"] and got_codes == exp_codes
        if ok:
            passed += 1
        mark = "PASS" if ok else "FAIL"
        print(f"{case['case_id']:<28} {status:<12} {case['expected_status']:<12} {mark:<8} {got_codes}")

    print("-" * 78)
    pct = (passed / len(cases)) * 100 if cases else 0.0
    print(f"Score: {passed}/{len(cases)} ({pct:.1f}%)\n")
    return 0 if passed == len(cases) else 1


async def run_live(samples_dir: Path) -> int:
    settings = get_settings()
    if not (settings.gemini_api_key or settings.openai_api_key):
        print("ERROR: Set GEMINI_API_KEY or OPENAI_API_KEY before running --mode live.")
        return 1

    files = sorted(
        p for p in samples_dir.glob("*") if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}
    )
    if not files:
        print(f"No PDF/PNG/JPG files found in {samples_dir}. Add anonymized invoices and re-run.")
        return 1

    router = LLMRouter(settings)
    rows: list[dict] = []
    total_cost = 0.0
    total_latency = 0

    print(f"\nBillBridge AI Live LLM Benchmark — {len(files)} files")
    print("-" * 82)
    print(f"{'FILE':<30} {'MODEL':<18} {'STATUS':<13} {'LATENCY':<9} {'COST':<10} FLAGS")
    print("-" * 82)

    for path in files:
        raw = path.read_bytes()
        mime = detect_allowed_file_type(raw, path.name)
        res = await router.extract(file_bytes=raw, mime_type=mime, filename=path.name, max_pages=5)
        flags, status = validate_extraction(res.extraction)
        cost = float(res.cost_usd)
        total_cost += cost
        total_latency += res.latency_ms
        flag_codes = [f.code for f in flags]
        print(
            f"{path.name[:29]:<30} {res.model:<18} {status:<13} "
            f"{res.latency_ms:>5}ms   ${cost:.6f}  {flag_codes}"
        )
        rows.append(
            {
                "file": path.name,
                "model": res.model,
                "status": status,
                "latency_ms": res.latency_ms,
                "cost_usd": cost,
                "tokens_in": res.tokens_in,
                "tokens_out": res.tokens_out,
                "vendor": res.extraction.vendor_name,
                "total": res.extraction.total_amount,
                "currency": res.extraction.currency,
                "flags": flag_codes,
            }
        )

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "timestamp": datetime.now(UTC).isoformat(),
        "count": len(rows),
        "avg_latency_ms": round(total_latency / len(rows), 1),
        "avg_cost_usd": round(total_cost / len(rows), 6),
        "total_cost_usd": round(total_cost, 6),
        "results": rows,
    }
    out_file = out_dir / "latest.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("-" * 82)
    print(f"Avg latency: {report['avg_latency_ms']} ms | Avg cost/doc: ${report['avg_cost_usd']:.6f}")
    print(f"Saved report to {out_file}\n")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["deterministic", "live"], default="deterministic")
    parser.add_argument("--file", default=str(ROOT / "eval" / "golden_set.json"))
    parser.add_argument("--samples", default=str(ROOT / "eval" / "samples"))
    args = parser.parse_args()
    if args.mode == "live":
        raise SystemExit(asyncio.run(run_live(Path(args.samples))))
    raise SystemExit(run_deterministic(Path(args.file)))


if __name__ == "__main__":
    main()
