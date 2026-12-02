# Soundcheck — enterprise AI assurance dashboard (public edition)

Part of The Intelligent Enterprise Lab, an independent portfolio built around a fictional company, Common Chord Global. All company data is synthetic.

Soundcheck shows how AI recommendations for Chord, a governed commercial-decision application, were tested:
- a structured comparison of three AI assistants on three synthetic scenarios;
- two rounds of adversarial testing;
- the regression suites of the portfolio applications;
- the defects that were found and how they were corrected.

## What this edition contains
- `evidence/public_evidence.json` holds structured summaries only. They were computed from the private evaluation evidence by the dashboard's own tested functions.
- `evidence/public_manifest.json` holds the SHA-256 of that file, which the app checks on every start. It also lists the private sources as labels and hashes only.
- If the file has been altered, the dashboard shows nothing (it fails closed).

This edition does **not** contain:
- raw model responses or briefings;
- AI-written rationales (paraphrased evaluator assessments are shown instead);
- private project records, branch names, commit ids or repository paths.

## How to read it
- These are **historical** results from 2026-11-25, measured on the private evaluation assets. They are not results on the public enterprise corpus, and nothing is re-run when you open the page.
- Nine responses (one per provider per scenario). There is no statistical significance and no model ranking.
- Structured validation is not semantic verification.
- Counts are never summed across units.

## Run locally
```
pip install -r requirements.txt pytest
streamlit run streamlit_app.py
pytest tests -q
```
Python 3.13. There are no API keys, no paid services and no network calls. The app is read-only, with nothing written or stored per visitor.
