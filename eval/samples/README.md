# Live Evaluation Samples

Drop anonymized vendor invoice PDFs, PNGs, or JPEGs here (DO NOT commit real customer PII or private invoices to public Git!).

Then run:
```bash
python eval/run_eval.py --mode live --samples eval/samples
```
Results are saved to `eval/results/latest.json` (git-ignored) so you can paste real latency, accuracy, and cost-per-invoice numbers into `docs/CASE_STUDY.md`.
