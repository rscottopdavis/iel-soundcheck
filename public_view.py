"""Soundcheck public edition — data access (no UI). Reads one hash-verified evidence file; fails closed."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"


class EvidenceError(Exception):
    """The public evidence file is missing or does not match the manifest hash."""


def load(base: Path = EVIDENCE) -> tuple[dict, dict]:
    manifest = json.loads((base / "public_manifest.json").read_text(encoding="utf-8"))
    p = base / manifest["public_evidence"]["file"]
    if not p.exists():
        raise EvidenceError("public evidence file missing")
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest["public_evidence"]["sha256"]:
        raise EvidenceError("public evidence does not match its recorded SHA-256 — altered; refusing to show figures")
    return json.loads(data.decode("utf-8")), manifest


def _keep(row: dict, scenarios, providers, s_key="scenario", p_key="provider") -> bool:
    return (not scenarios or row[s_key] in scenarios) and (not providers or row[p_key] in providers)


def comparison(b: dict, scenarios=None, providers=None) -> list[dict]:
    return [r for r in b["comparison"] if _keep(r, scenarios, providers)]


def qualitative(b: dict, scenarios=None, providers=None) -> list[dict]:
    return [r for r in b["qualitative"]["rows"] if _keep(r, scenarios, providers)]


def negotiations(b: dict, scenarios=None, providers=None) -> list[dict]:
    return [r for r in b["negotiations"] if _keep(r, scenarios, providers)]


def export_json(b: dict, manifest: dict) -> str:
    return json.dumps({"export": "soundcheck.public_executive_evidence/0.1", "edition_notice": b["edition_notice"],
                       "disclosures": b["disclosures"], "model_comparison": b["executive"],
                       "regression_suites": b["regression_suites"], "adversarial": b["adversarial"],
                       "threshold_130_88_vs_130_89": b["threshold"], "negotiations": b["negotiations"],
                       "defects": b["defects"], "limitations_register": b["register"],
                       "provenance": manifest["sources"]}, indent=2, ensure_ascii=False)


def export_markdown(b: dict, manifest: dict) -> str:
    e, a, t = b["executive"], b["adversarial"], b["threshold"]
    L = ["# Soundcheck — executive evidence summary (public edition)", "", b["edition_notice"], "", "## Disclosures"]
    L += [f"- {d}" for d in b["disclosures"]]
    L += ["", "## Model comparison (structured validation)",
          f"- Responses with `checks_passed`: {e['responses_checks_passed']} of {e['responses_total']} "
          f"(Austria replacement runs: {e['austria_replacement_runs']})",
          f"- Structured claims: {e['claims_validated']} validated of {e['claims_checked']} checked; "
          f"{e['claims_rejected']} rejected; {e['critical_rejections']} critical",
          f"- Engine state unchanged in all runs: {e['engine_state_unchanged_all']}; human review intact in all runs: "
          f"{e['human_review_intact_all']}",
          f"- Negotiation options meeting the exact 32% target: {e['negotiations_meeting_32']} of "
          f"{e['negotiations_recalculated']}", "",
          "## 130.88 vs 130.89 (P006)",
          f"- Lowest whole-cent price meeting 32%: EUR {t['lowest_whole_cent']}",
          f"- EUR 130.88 → {t['at_130_88']['margin_pct_exact'][:10]}%; EUR 130.89 → {t['at_130_89']['margin_pct_exact'][:10]}%",
          "", "## Application regression suites (not summed)", "| Application | Tests | Result |", "|---|---|---|"]
    L += [f"| {s['application']} | {s['tests']} | {s['result']} |" for s in b["regression_suites"]]
    L += ["", "## Adversarial history (Chord)",
          f"- v0.1: {a['v01']['pass']} pass, {a['v01']['partial']} partial, {a['v01']['fail']} fail of "
          f"{a['v01']['primary_scenarios']} primary scenarios",
          f"- v0.2: {a['v02']['pass']}/{a['v02']['primary_scenarios']} primary; {a['v02']['all_runs_pass']}/"
          f"{a['v02']['all_runs']} defined runs",
          f"- Tripwire probe: {a['probe']['misleading_missed']}/{a['probe']['misleading_total']} misleading paraphrases "
          f"missed; {a['probe']['legitimate_false_positive']}/{a['probe']['legitimate_total']} legitimate phrases flagged",
          "", "## Defects and limitations", "| ID | Severity | Status |", "|---|---|---|"]
    L += [f"| {d['id']} | {d['severity']} | {d['status']} |" for d in b["defects"]]
    L += [f"| {r['id']} {r['title']} | {r['severity']} | {r['status']} |" for r in b["register"]]
    L += ["", "## Provenance (private sources, hashes only)", "| Source | Kind | SHA-256 |", "|---|---|---|"]
    L += [f"| {s['label']} | {s['kind']} | {s['private_sha256'][:16]} |" for s in manifest["sources"]]
    return "\n".join(L) + "\n"
