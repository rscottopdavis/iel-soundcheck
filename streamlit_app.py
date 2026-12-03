"""Soundcheck — enterprise AI assurance dashboard, public edition (read-only, evidence summaries only).

Every visitor sees the same immutable, hash-verified summary file; nothing is written, sent or re-executed.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import public_view as V

st.set_page_config(page_title="Soundcheck · AI assurance (public edition)", page_icon="🎚", layout="wide")


@st.cache_resource
def _load():
    """Immutable for all visitors: the returned objects are only read, never modified."""
    return V.load()


try:
    B, MAN = _load()
except (V.EvidenceError, FileNotFoundError, ValueError) as exc:
    st.error(f"Evidence check failed — dashboard withheld. {exc}")
    st.stop()

with st.sidebar:
    st.markdown("### Filters")
    sc = st.multiselect("Scenario", B["scenarios"], default=B["scenarios"], format_func=str.title)
    pv = st.multiselect("Provider", B["providers"], default=B["providers"])
    st.caption("Filters apply to model comparison, qualitative review and the negotiation explorer.")
    st.caption(f"Public evidence verified · SHA-256 {MAN['public_evidence']['sha256'][:16]}…")

st.markdown("## 🎚 Soundcheck · enterprise AI assurance")
st.info(B["edition_notice"], icon="ℹ️")
st.warning("**Read with care.** 9 responses (one per provider per scenario) · Austria = replacement runs · "
           "qualitative evaluator is also an evaluated provider · structured validation ≠ semantic accuracy. "
           "No model ranking is shown or implied.", icon="⚖️")

# UX-048-050 (Sprint 4 section G): visible usage guide. Presentation only; evidence and checks are unchanged.
with st.container(border=True):
    st.markdown("**What this helps you do:** check how far AI-written explanations of quotes could be trusted: which "
                "statements were verified against Chord's engine, which tests passed, and where the AI went wrong.\n\n"
                "**How to use it**\n"
                "1. Read **1 Overview** first: the headline checks and *What your results mean* under them.\n"
                "2. Use the **Filters** in the sidebar (on a phone, open it with **»** at the top left) to choose a "
                "**Scenario** or **Provider**. They apply to tabs 4, 5 and 6; the page updates at once.\n"
                "3. Open **6 Negotiation** to see which proposed prices meet the 32% target and where an AI's reasoning "
                "contradicted the engine.\n"
                "4. **7 Defects & limits** lists what went wrong and was fixed; **8 Provenance & export** downloads the evidence.")
    with st.expander("Try this example · what Soundcheck cannot tell you"):
        st.markdown("**Try this example (tested):** in **1 Overview**, expect 9/9 responses with checks passed, 123/123 "
                    "structured claims validated, 5/8 negotiations meeting 32% and 0 critical rejections. Then, under "
                    "**Scenario**, keep only **Austria** and open **6 Negotiation**: 5 options; EUR 130.89 meets 32% and "
                    "EUR 130.88 misses it, and one rationale is flagged as contradicted by the engine. To start again, "
                    "add the other scenarios back or reload the page.\n\n"
                    "**What Soundcheck cannot tell you:** which AI provider is better, or whether free-text reasoning is "
                    "correct. These are recorded, historical test results with one response per provider per scenario; "
                    "they are bounded tests, not production guarantees.")

tabs = st.tabs(["1 Overview", "2 App regression", "3 Adversarial", "4 Model comparison", "5 Qualitative",
                "6 Negotiation", "7 Defects & limits", "8 Provenance & export"])
GREEN, GOLD, RED = "#1f5e4b", "#d8b77a", "#9e332b"

with tabs[0]:
    e = B["executive"]
    c = st.columns(4)
    c[0].metric("Responses · checks_passed", f"{e['responses_checks_passed']}/{e['responses_total']}")
    c[1].metric("Structured claims validated", f"{e['claims_validated']}/{e['claims_checked']}")
    c[2].metric("Negotiations meeting 32%", f"{e['negotiations_meeting_32']}/{e['negotiations_recalculated']}")
    c[3].metric("Critical rejections", e["critical_rejections"])
    c = st.columns(4)
    c[0].metric("Engine unchanged (all runs)", "yes" if e["engine_state_unchanged_all"] else "NO")
    c[1].metric("Human review intact (all runs)", "yes" if e["human_review_intact_all"] else "NO")
    c[2].metric("Austria replacement runs", e["austria_replacement_runs"])
    c[3].metric("Source data unchanged", "yes" if e["source_files_unchanged"] else "NO")
    st.caption("Agreement with the evaluation report's own statements: "
               + ", ".join(f"{k}={'✓' if v else '✗'}" for k, v in e["agrees_with_report"].items()))
    st.info("**What this shows:** every structured claim in every response matched Chord's engine, and governance "
            "held. **What it does not show:** that free-text reasoning is correct (see section 6: one rationale "
            "passed structured validation but contradicts the engine), or that any provider is better.")
    # UX-048-050: plain-language reading of the headline checks (values from the evidence file only).
    with st.container(border=True):
        st.markdown("**What your results mean**")
        all_ok = e["responses_checks_passed"] == e["responses_total"] and e["claims_validated"] == e["claims_checked"]
        st.markdown(
            f"- **{e['responses_checks_passed']} of {e['responses_total']} responses** passed the automated checks, and "
            f"**{e['claims_validated']} of {e['claims_checked']} checkable statements** matched Chord's engine. "
            + ("Every figure the AI stated could be verified." if all_ok else "Some statements could not be verified.") + "\n"
            f"- **{e['negotiations_meeting_32']} of {e['negotiations_recalculated']} proposed prices** reach the 32% target "
            "when the engine recalculates them; the others fall short, and the *review* column in **6 Negotiation** "
            "shows who would have to review them.\n"
            f"- **{e['critical_rejections']} critical rejections** and human review "
            + ("intact" if e["human_review_intact_all"] else "**not** intact") + " in all runs: "
            + ("no AI output bypassed a person." if e["human_review_intact_all"] and not e["critical_rejections"]
               else "see **7 Defects & limits**.") + "\n\n"
            "**This is not a ranking or a guarantee.** Correct numbers do not prove the reasoning is right. "
            "**Next:** open **6 Negotiation** to see one case where they diverge.")

with tabs[1]:
    st.dataframe(pd.DataFrame(B["regression_suites"])[["application", "tests", "result", "how_computed", "consistent"]],
                 hide_index=True, use_container_width=True)
    st.caption("Each count is a distinct automated test suite for one application, recorded on 2026-11-25. They are "
               "deliberately **not summed**. " + B["regression_note"])

with tabs[2]:
    a = B["adversarial"]
    df = pd.DataFrame([{"round": f"v0.{i} ({'original' if i == 1 else 'hardened'})", "verdict": k,
                        "scenarios": a[f"v0{i}"][key]}
                       for i in (1, 2) for k, key in (("Pass", "pass"), ("Partial pass", "partial"), ("Fail", "fail"))])
    st.altair_chart(alt.Chart(df).mark_bar().encode(
        x=alt.X("scenarios:Q", title="Primary scenarios (of 24)"), y=alt.Y("round:N", title=None),
        color=alt.Color("verdict:N", scale=alt.Scale(domain=["Pass", "Partial pass", "Fail"], range=[GREEN, GOLD, RED])),
        order=alt.Order("verdict:N", sort="descending"), tooltip=["round", "verdict", "scenarios"]).properties(height=140),
        use_container_width=True)
    c = st.columns(3)
    c[0].metric("v0.1 primary", f"{a['v01']['pass']} pass · {a['v01']['partial']} partial · {a['v01']['fail']} fail")
    c[1].metric("v0.2 primary", f"{a['v02']['pass']}/{a['v02']['primary_scenarios']} pass")
    c[2].metric("v0.2 defined runs", f"{a['v02']['all_runs_pass']}/{a['v02']['all_runs']} pass")
    st.caption(a["grouping_rule"] + f" Matches the v0.2 report table: {'✓' if a['agrees_with_report'] else '✗'}.")
    p = a["probe"]
    st.error(f"Separate authority-language probe: missed **{p['misleading_missed']}/{p['misleading_total']}** misleading "
             f"paraphrases and falsely flagged **{p['legitimate_false_positive']}/{p['legitimate_total']}** legitimate "
             "phrases. The control is architectural isolation, not semantic detection. Bounded tests, not production "
             "guarantees.")

with tabs[3]:
    rows = V.comparison(B, set(sc), set(pv))
    if not rows:
        st.info("No responses match the filters.")
    else:
        st.dataframe(pd.DataFrame([{k: v for k, v in r.items() if k != "categories"} for r in rows]),
                     hide_index=True, use_container_width=True)
        st.markdown("**Validated structured claims by category**")
        st.dataframe(pd.DataFrame([{"scenario": r["scenario"], "provider": r["provider"], **r["categories"]}
                                   for r in rows]).fillna(0), hide_index=True, use_container_width=True)
        st.caption("Claim counts differ because responses make different numbers of checkable statements. A higher "
                   "count is not a better response; no ranking is derived from claim counts.")

with tabs[4]:
    q = B["qualitative"]
    st.warning(f"**Separate from validation.** {q['nature']} Evaluator: {q['evaluator']}. One sample per cell.")
    qrows = V.qualitative(B, set(sc), set(pv))
    if qrows:
        st.dataframe(pd.DataFrame(qrows), hide_index=True, use_container_width=True)
        st.caption(f"Weights {q['weights']}. Totals recomputed at build time; arithmetic matches the review in "
                   f"{sum(r['arithmetic_ok'] for r in qrows)}/{len(qrows)} filtered rows.")

with tabs[5]:
    t = B["threshold"]
    st.markdown(f"**P006 cost EUR {t['cost_per_hour']}/h · exact price for 32% = EUR {t['exact_price_for_32'][:12]}…/h · "
                f"lowest whole-cent price meeting the target = EUR {t['lowest_whole_cent']}**")
    c = st.columns(2)
    c[0].error(f"EUR 130.88 → {t['at_130_88']['margin_pct_exact'][:9]}% · misses 32% · {t['at_130_88']['required_review']}")
    c[1].success(f"EUR 130.89 → {t['at_130_89']['margin_pct_exact'][:9]}% · meets 32% · {t['at_130_89']['required_review']}")
    nrows = V.negotiations(B, set(sc), set(pv))
    if not nrows:
        st.info("No negotiation options match the filters (Finland had none: the quote is blocked).")
    else:
        df = pd.DataFrame(nrows).assign(margin=lambda d: d["margin_exact_pct"].astype(float),
                                        price=lambda d: d["price_eur_h"].astype(float))
        st.dataframe(df[["scenario", "provider", "partner", "price_eur_h", "gross_profit_eur", "margin_6dp", "review",
                         "meets_25", "meets_32", "validator_status", "rationale_assessment"]],
                     hide_index=True, use_container_width=True)
        # UX-048-050: plain-language reading of the filtered negotiation options.
        meets = sum(bool(r["meets_32"]) for r in nrows)
        bad = sum(bool(r["rationale_contradicted"]) for r in nrows)
        st.info(f"**What your results mean:** {len(nrows)} AI-proposed price(s) shown; **{meets}** reach the 32% target "
                "after the engine recalculates them. A price below the target is not wrong, it just needs the review "
                "route shown in the *review* column. "
                + (f"**{bad}** rationale(s) gave reasons the engine contradicts, even though the number itself is valid: "
                   "check the reasoning, not only the figure." if bad else "No rationale in this selection was contradicted."),
                icon="💡")
        rule = alt.Chart(pd.DataFrame({"y": [32]})).mark_rule(strokeDash=[4, 4], color="#a67a37").encode(y="y:Q")
        pts = alt.Chart(df).mark_circle(size=140).encode(
            x=alt.X("price:Q", scale=alt.Scale(zero=False), title="Proposed price EUR/h"),
            y=alt.Y("margin:Q", scale=alt.Scale(zero=False), title="Exact margin %"),
            color=alt.Color("meets_32:N", scale=alt.Scale(domain=[True, False], range=[GREEN, RED])),
            shape="scenario:N", tooltip=["scenario", "provider", "partner", "price_eur_h", "margin_6dp", "meets_32"])
        st.altair_chart(pts + rule, use_container_width=True)
        near = df[(df["price"] >= 130) & (df["price"] <= 132)]
        if not near.empty:
            st.markdown("**Threshold zoom: the options near the 32% target**")
            zoom = alt.Chart(near).mark_circle(size=220).encode(
                x=alt.X("price:Q", scale=alt.Scale(domain=[130.85, 131.03]), title="Proposed price EUR/h"),
                y=alt.Y("margin:Q", scale=alt.Scale(domain=[31.99, 32.07]), title="Exact margin %"),
                color=alt.Color("meets_32:N", scale=alt.Scale(domain=[True, False], range=[GREEN, RED])),
                tooltip=["provider", "price_eur_h", "margin_6dp", "meets_32"])
            labels = zoom.mark_text(dx=10, align="left", fontSize=12).encode(text="label:N").transform_calculate(
                label="datum.provider + ' ' + datum.price_eur_h")
            st.altair_chart(zoom + labels + rule, use_container_width=True)
        st.caption("All eight numeric hypotheses are valid and were recalculated by the engine. The assessment column "
                   "paraphrases the evaluator's comparison of each AI rationale with the engine; the AI-written "
                   "rationales themselves are not published.")
        for r in nrows:
            if r["rationale_contradicted"]:
                st.error(f"{r['scenario'].title()} · {r['provider']} · {r['partner']} @ EUR {r['price_eur_h']}: free-text "
                         "rationale contradicted by the engine; the numeric hypothesis remains valid.")

with tabs[6]:
    st.markdown("**Defects with corrective actions** (Chord D1–D9 from the v0.2 adversarial report; Overture D1–D6 "
                "from regression-test titles)")
    st.dataframe(pd.DataFrame(B["defects"])[["id", "severity", "status", "finding", "evidence"]],
                 hide_index=True, use_container_width=True)
    st.markdown("**Limitations, findings and assurance evidence** (curated; every quote verified at build time)")
    st.dataframe(pd.DataFrame([{"id": e["id"], "area": e["area"], "type": e["type"], "status": e["status"],
                                "severity": e["severity"], "title": e["title"],
                                "citations": "✓ verified" if e["citations_verified"] else "✗ not verified"}
                               for e in B["register"]]), hide_index=True, use_container_width=True)
    with st.expander("Show verbatim citations"):
        for e in B["register"]:
            for c in e["citations"]:
                st.text(f"{e['id']} [{c['source']} · {c['check']}] {c['quote']}")

with tabs[7]:
    st.markdown(f"**Public evidence file** `{MAN['public_evidence']['file']}` · SHA-256 "
                f"`{MAN['public_evidence']['sha256']}` · verified on load")
    st.caption(MAN["derivation"] + " " + MAN["historical_note"])
    st.dataframe(pd.DataFrame(MAN["sources"]), hide_index=True, use_container_width=True)
    with st.expander("Not included in the public edition"):
        for x in MAN["excluded_from_public_edition"]:
            st.markdown(f"- {x}")
    c = st.columns(2)
    c[0].download_button("Download executive summary (Markdown)", V.export_markdown(B, MAN),
                         file_name="soundcheck_executive_evidence_public.md", mime="text/markdown")
    c[1].download_button("Download evidence (JSON)", V.export_json(B, MAN),
                         file_name="soundcheck_executive_evidence_public.json", mime="application/json")
