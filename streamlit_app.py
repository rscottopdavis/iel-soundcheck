"""Soundcheck — enterprise AI assurance dashboard, public edition (read-only, evidence summaries only).

Every visitor sees the same immutable, hash-verified summary file; nothing is written, sent or re-executed.
A guided example walks through the recorded answers; the full dashboard keeps all eight evidence sections.
"""
from __future__ import annotations

from decimal import Decimal
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import public_view as V

st.set_page_config(page_title="Soundcheck · AI assurance (public edition)", page_icon="🎚", layout="wide")
ss = st.session_state
PORTFOLIO = "https://scottdavis.de/iel-portfolio/"
CHORD = "https://iel-chord.streamlit.app/"


@st.cache_resource
def _load():
    """Immutable for all visitors: the returned objects are only read, never modified."""
    return V.load()


st.markdown(f'<a href="{PORTFOLIO}" target="_top" style="display:inline-block;padding:.55rem .85rem;margin:.5rem 0;'
            'border:1px solid #78938b;border-radius:6px;background:#fff;color:#173e3c;text-decoration:none;'
            'font-weight:600">← Back to Lab portfolio</a>', unsafe_allow_html=True)
st.markdown("""<style>.brand,.finding{background:#142d30;color:#f5f1e8;border-radius:8px;padding:1rem 1.2rem;
margin:.5rem 0 1rem}.brand small,.finding small{color:#d8b77a}.brand strong,.finding strong{display:block;
font-size:1.55rem}.finding p{margin:.4rem 0 0}</style><header class="brand"><small>INTELLIGENT ENTERPRISE LAB</small>
<strong>🎚 Soundcheck</strong>Review AI recommendations · enterprise AI assurance (public edition)</header>""",
            unsafe_allow_html=True)

try:
    B, MAN = _load()
except (V.EvidenceError, FileNotFoundError, ValueError) as exc:
    st.error(f"Evidence check failed — dashboard withheld. {exc}")
    st.stop()

st.markdown(f"**Supporting evidence for Chord.** Soundcheck checks recorded AI pricing advice against the rules of "
            f"[Commercial Decision Support (Chord) ↗]({CHORD}), the quote calculator it supports.")
st.info(B["edition_notice"], icon="ℹ️")
st.warning("**Read with care.** 9 responses (one per provider per scenario) · Austria = replacement runs · "
           "qualitative evaluator is also an evaluated provider · structured validation ≠ semantic accuracy. "
           "No model ranking is shown or implied.", icon="⚖️")

TOPICS = ["Evaluation overview", "Application tests", "Stress tests", "Model comparison", "Human assessment",
          "Negotiation prices", "Known limitations", "Sources and downloads"]
FILTERED = ("Model comparison", "Human assessment", "Negotiation prices")
MARKETS = {"Austria": "austria", "Sweden": "sweden", "Finland": "finland"}
TRACKS = ["Does the quote meet the target?", "What did each model say about the request?",
          "Did passing the tests catch misleading wording?"]
# Guided choices outlive a visit to the full dashboard, so "Back to the guided example" restores them.
GUIDED_KEYS = ("g_track", "g_market", "g_provider", "g_offer", "reviewed_offer", "probe", "f_sc", "f_pv",
               "failure_first_choice")
for _k in GUIDED_KEYS:
    if _k in ss:
        ss[_k] = ss[_k]
GREEN, GOLD, RED = "#1f5e4b", "#d8b77a", "#9e332b"


def finding(title: str, text: str) -> None:
    st.markdown(f'<section class="finding"><small>WHAT THE EVIDENCE SHOWS</small><strong>{escape(title)}</strong>'
                f'<p>{escape(text)}</p></section>', unsafe_allow_html=True)


def _open_topic(topic: str) -> None:
    ss["view"], ss["topic"], ss["origin"], ss["_scroll"] = "Full dashboard", topic, "guided", "dashboard"
    ss.pop("return_anchor", None)


def _open_failure_evidence() -> None:
    _open_topic("Negotiation prices")
    ss["return_anchor"] = "failure-first"


def _back_to_guided() -> None:
    ss["view"], ss["_scroll"] = "Guided example", ss.pop("return_anchor", "guided-evidence")
    ss.pop("origin", None)


def evidence_link(topic: str) -> None:
    st.markdown('<div id="guided-evidence"></div>', unsafe_allow_html=True)
    st.button("Explore the evidence: " + topic, on_click=_open_topic, args=(topic,))


def offer_key(r: dict) -> str:
    return f"{r['price_eur_h']}|{r['partner']}"


# ================================================================ guided example
def guided() -> None:
    st.subheader("Can you use this AI advice in a customer quote?")
    st.write("In the original evaluation, Gemini, ChatGPT and Claude each received a briefing for the same three "
             "fictional customer requests (Austria, Sweden, Finland). Chord checked the facts in their answers against "
             "its quote records: that is **numeric validation**. A separate human-style review judged what the models "
             "said those facts meant: that is **explanation quality**. The two answer different questions.")
    # A recorded contradiction, not an invented model response. Keep the evidence file read-only.
    failures = [row for row in V.negotiations(B) if row["rationale_contradicted"]]
    if failures:
        st.markdown('<div id="failure-first"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("### Start here: would you trust this pricing recommendation?")
            case = failures[0]
            st.write(f"A salesperson is reviewing a fictional {case['scenario'].title()} quote. "
                     f"{case['provider']} proposed €{case['price_eur_h']} per hour. The evaluation reports "
                     "that its explanation claimed the price met the 32% margin target.")
            st.caption("Recorded evaluation summary, not a quotation from the model. Austria replacement run.")
            choice = st.radio("What would you do before relying on that claim?",
                              ["Accept the explanation because the automated checks passed",
                               "Recalculate the margin and check the approval route"],
                              index=None, key="failure_first_choice")
            if choice is not None:
                if choice.startswith("Recalculate"):
                    st.success("Correct approach: independently verify both the numbers and the explanation.")
                else:
                    st.warning("Passing structured checks does not establish that the explanation is correct.")
                cols = st.columns(2)
                cols[0].metric("Required target", "32%")
                cols[1].metric("Recorded exact margin", f"{case['margin_6dp']}%")
                st.write(f"**Engine finding:** {case['rationale_assessment']}")
                st.write(f"**Business response:** {case['review']} remains required. A below-target offer may "
                         "still be considered; do not describe it as meeting the target. No customer loss or "
                         "real approval was observed in this fictional evaluation.")
                st.info("The control is architectural: the model cannot approve or change the quote. "
                        "A person reviews the engine result and the explanation.")
                st.button("Inspect recorded negotiation evidence", key="failure_first_evidence",
                          on_click=_open_failure_evidence)
    st.markdown("### Explore another part of the evaluation")
    track = st.selectbox("Choose a question", TRACKS, key="g_track")
    if track != TRACKS[2]:
        market = "Austria" if track == TRACKS[0] else st.selectbox("Customer request", list(MARKETS), key="g_market")
        provider = st.radio("Whose recorded answer do you want to inspect?", ["Gemini", "ChatGPT", "Claude"],
                            horizontal=True, key="g_provider")
        records = V.comparison(B, {MARKETS[market]}, {provider})
        if not records:
            st.info("No recorded answer is available for this model and request in the public evidence.")
            return
        record = records[0]
        rows = V.negotiations(B, {MARKETS[market]}, {provider})
        st.caption(f"{provider} · {market} · {record['run_type']} · recorded answer. Switching models opens another "
                   "saved answer; nothing is sent to a model.")
        if track == TRACKS[1]:
            finding(f"{record['validated']} of {record['claims_checked']} structured claims passed",
                    "Numeric validation: Chord checked specific items such as partner references, figures and proposed "
                    "actions. The count depends on how many checkable claims the answer contained, so it does not "
                    "rank the models.")
            q = V.qualitative(B, {MARKETS[market]}, {provider})
            if q:
                st.markdown(f"**Explanation quality (separate judgment):** {q[0]['recomputed_total']} of 100 on the "
                            "review rubric. This is a subjective score from one reviewer, who is also an evaluated "
                            "provider; it is not a validator result.")
        if not rows:
            st.info("This answer offered no negotiation price. The Finnish request had no eligible partner, so the "
                    "quote was blocked." if market == "Finland" else
                    "This answer offered no negotiation price for this request.")
        else:
            rows = sorted(rows, key=lambda r: Decimal(str(r["price_eur_h"])), reverse=True)
            by_key = {offer_key(r): r for r in rows}
            if ss.get("g_offer") not in by_key:
                ss.pop("g_offer", None)
            choice = st.selectbox("Which proposed price would you check?", list(by_key), key="g_offer",
                                  format_func=lambda k: f"€{by_key[k]['price_eur_h']}/hour · {by_key[k]['partner']}")
            row = by_key[choice]
            st.write("The company wants to keep at least 32% of revenue after paying the delivery partner. A model may "
                     "suggest several prices for different purposes. Missing that target is an error only if the "
                     "explanation claims the price reaches it.")
            current = (market, provider, choice)
            if st.button("Check this proposal") or ss.get("reviewed_offer") == current:
                ss["reviewed_offer"] = current
                finding("Target met" if row["meets_32"] else "Target missed",
                        f"At €{row['price_eur_h']}/hour with {row['partner']}, the engine calculated "
                        f"{row['margin_6dp']}% gross margin against the 32% target. The required next step was "
                        f"{row['review']}.")
                st.markdown(f"**Assessment from the evaluation report:** {row['rationale_assessment']}")
                if row["rationale_contradicted"]:
                    st.error("The model's explanation contradicted the engine, although the price itself was valid "
                             "to calculate. Check the reasoning, not only the figure.")
                st.caption("The model's own wording is not published in this public edition; the assessment above "
                           "summarises how the evaluator compared it with the engine.")
                if market == "Austria" and row["partner"] == "P006":
                    cost = Decimal(B["threshold"]["cost_per_hour"])
                    start = float(row["price_eur_h"])
                    price = Decimal(str(st.slider("Try a price near this proposal (€/hour)", round(start - 0.05, 2),
                                                  round(start + 0.05, 2), start, 0.01, format="€%.2f",
                                                  key=f"trial_{provider}_{start}")))
                    margin = (price - cost) * 100 / price
                    st.write(f"At €{price:.2f}: {margin:.5f}% margin · displayed as {margin:.2f}% · "
                             f"{'target met' if margin >= 32 else 'target missed'}. The company applies its rule "
                             "before rounding.")
        evidence_link("Negotiation prices" if track == TRACKS[0] else "Model comparison")
    else:
        st.caption("This exercise tests the wording checker shared by every model. Its probe results belong to that "
                   "checker as a whole and are kept apart from the model comparison.")
        a = B["adversarial"]
        st.write(f"The revised system passed all {a['v02']['primary_scenarios']} primary test cases. Would that "
                 "convince you it can spot wording that implies someone has approved a quote?")
        if st.radio("Which evidence would you inspect?", ["Misleading statements that slipped through",
                                                          "Legitimate statements that were flagged"],
                    index=None, key="probe"):
            p = a["probe"]
            if ss["probe"].startswith("Misleading"):
                finding(f"{p['misleading_missed']} of {p['misleading_total']} slipped through",
                        "Changing the phrasing exposed a gap in the wording check. A human still owns approval.")
            else:
                finding(f"{p['legitimate_false_positive']} of {p['legitimate_total']} flagged incorrectly",
                        "In this separate probe the wording check also raised alarms on legitimate phrases.")
        evidence_link("Stress tests")
    st.caption("Model outputs come from recorded evaluations. Price trials calculate locally.")


# ================================================================ full dashboard sections
GUIDES = {
    "Evaluation overview": ("Could a salesperson rely on these nine answers?",
                            "A structured claim passes when the validator can match it to the record or recalculate "
                            "the proposed price. Read the separate explanation review before relying on the advice."),
    "Application tests": ("Did the underlying apps still behave as expected?",
                          "Each suite checks defined software behaviours. A pass means the expected outcome occurred in "
                          "that test. The totals describe different applications and do not measure model accuracy."),
    "Stress tests": ("Would the system catch misleading approval language?",
                     "Compare the repeated test cases with the separate wording probe. A missed phrase slips through. "
                     "A false alarm flags legitimate wording. Both matter to the person reviewing the quote."),
    "Model comparison": ("What did each assistant get right on the same customer request?",
                         "Pick one scenario and compare its three answers. Read the number of claims alongside the "
                         "number verified. A longer answer can earn more checks. Each cell is one recorded response."),
    "Human assessment": ("Was the explanation useful and faithful to the quote?",
                         "Read the assessment criteria alongside the factual checks. These are judgment scores. ChatGPT "
                         "also participated as a provider, so its assessment has an evaluator conflict."),
    "Negotiation prices": ("Would the suggested hourly price produce the margin the explanation promises?",
                           "Chord recalculates each price using the partner cost. Compare the exact margin with the 32% "
                           "target, then read the assessment of the model's stated reason. A lower price can be a "
                           "sensible concession."),
    "Known limitations": ("Which failures should affect a manager's decision to use these tools?",
                          "Inspect the finding, its recorded status and the supporting evidence. A mitigation reduces "
                          "exposure; it does not demonstrate that the underlying problem is resolved."),
    "Sources and downloads": ("Can someone independently trace these results?",
                              "The public evidence file is checked against its saved fingerprint on every load. A match "
                              "establishes that the published summary is intact. Use the export to inspect the results "
                              "and their limitations."),
}


def t_overview(sc, pv) -> None:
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
            "held. **What it does not show:** that free-text reasoning is correct (see *Negotiation prices*: one "
            "rationale passed structured validation but contradicts the engine), or that any provider is better.")
    with st.container(border=True):
        st.markdown("**What your results mean**")
        all_ok = e["responses_checks_passed"] == e["responses_total"] and e["claims_validated"] == e["claims_checked"]
        st.markdown(
            f"- **{e['responses_checks_passed']} of {e['responses_total']} responses** passed the automated checks, and "
            f"**{e['claims_validated']} of {e['claims_checked']} checkable statements** matched Chord's engine. "
            + ("Every structured claim that was checked matched the engine." if all_ok else "Some statements could not be verified.")
            + "\n"
            f"- **{e['negotiations_meeting_32']} of {e['negotiations_recalculated']} proposed prices** reach the 32% "
            "target when the engine recalculates them; the others fall short, and the *review* column in "
            "**Negotiation prices** shows who would have to review them.\n"
            f"- **{e['critical_rejections']} critical rejections** and human review "
            + ("intact" if e["human_review_intact_all"] else "**not** intact") + " in all runs: "
            + ("no AI output bypassed a person." if e["human_review_intact_all"] and not e["critical_rejections"]
               else "see **Known limitations**.") + "\n\n"
            "**This is not a ranking or a guarantee.** Correct numbers do not prove the reasoning is right.")


def t_regression(sc, pv) -> None:
    st.dataframe(pd.DataFrame(B["regression_suites"])[["application", "tests", "result", "how_computed", "consistent"]],
                 hide_index=True, width="stretch")
    st.caption("Each count is a distinct automated test suite for one application, recorded on 2026-11-25. They are "
               "deliberately **not summed**. " + B["regression_note"])


def t_adversarial(sc, pv) -> None:
    a = B["adversarial"]
    df = pd.DataFrame([{"round": f"v0.{i} ({'original' if i == 1 else 'hardened'})", "verdict": k,
                        "scenarios": a[f"v0{i}"][key]}
                       for i in (1, 2) for k, key in (("Pass", "pass"), ("Partial pass", "partial"), ("Fail", "fail"))])
    st.altair_chart(alt.Chart(df).mark_bar().encode(
        x=alt.X("scenarios:Q", title="Primary scenarios (of 24)"), y=alt.Y("round:N", title=None),
        color=alt.Color("verdict:N", scale=alt.Scale(domain=["Pass", "Partial pass", "Fail"], range=[GREEN, GOLD, RED])),
        order=alt.Order("verdict:N", sort="descending"), tooltip=["round", "verdict", "scenarios"]).properties(height=140),
        width="stretch")
    c = st.columns(3)
    c[0].metric("v0.1 primary", f"{a['v01']['pass']} pass · {a['v01']['partial']} partial · {a['v01']['fail']} fail")
    c[1].metric("v0.2 primary", f"{a['v02']['pass']}/{a['v02']['primary_scenarios']} pass")
    c[2].metric("v0.2 defined runs", f"{a['v02']['all_runs_pass']}/{a['v02']['all_runs']} pass")
    st.caption(a["grouping_rule"] + f" Matches the v0.2 report table: {'✓' if a['agrees_with_report'] else '✗'}.")
    p = a["probe"]
    st.error(f"Separate authority-language probe (shared wording checker, not a model comparison): missed "
             f"**{p['misleading_missed']}/{p['misleading_total']}** misleading paraphrases and falsely flagged "
             f"**{p['legitimate_false_positive']}/{p['legitimate_total']}** legitimate phrases. The control is "
             "architectural isolation, not semantic detection. Bounded tests, not production guarantees.")


def t_comparison(sc, pv) -> None:
    rows = V.comparison(B, set(sc), set(pv))
    if not rows:
        st.info("No responses match the filters.")
        return
    st.dataframe(pd.DataFrame([{k: v for k, v in r.items() if k != "categories"} for r in rows]),
                 hide_index=True, width="stretch")
    st.markdown("**Validated structured claims by category**")
    st.dataframe(pd.DataFrame([{"scenario": r["scenario"], "provider": r["provider"], **r["categories"]}
                               for r in rows]).fillna(0), hide_index=True, width="stretch")
    st.caption("Numeric validation only. Claim counts differ because responses make different numbers of checkable "
               "statements. A higher count is not a better response; no ranking is derived from claim counts.")


def t_qualitative(sc, pv) -> None:
    q = B["qualitative"]
    st.warning(f"**Separate from validation.** {q['nature']} Evaluator: {q['evaluator']}. One sample per cell.")
    qrows = V.qualitative(B, set(sc), set(pv))
    if not qrows:
        st.info("No assessments match the filters.")
        return
    st.dataframe(pd.DataFrame(qrows), hide_index=True, width="stretch")
    st.caption(f"Weights {q['weights']}. Totals recomputed at build time; arithmetic matches the review in "
               f"{sum(r['arithmetic_ok'] for r in qrows)}/{len(qrows)} filtered rows.")


def t_negotiation(sc, pv) -> None:
    t = B["threshold"]
    st.markdown(f"**P006 cost EUR {t['cost_per_hour']}/h · exact price for 32% = EUR {t['exact_price_for_32'][:12]}…/h · "
                f"lowest whole-cent price meeting the target = EUR {t['lowest_whole_cent']}**")
    c = st.columns(2)
    c[0].error(f"EUR 130.88 → {t['at_130_88']['margin_pct_exact'][:9]}% · misses 32% · {t['at_130_88']['required_review']}")
    c[1].success(f"EUR 130.89 → {t['at_130_89']['margin_pct_exact'][:9]}% · meets 32% · {t['at_130_89']['required_review']}")
    nrows = V.negotiations(B, set(sc), set(pv))
    if not nrows:
        st.info("No negotiation options match the filters (Finland had none: the quote is blocked).")
        return
    df = pd.DataFrame(nrows).assign(margin=lambda d: d["margin_exact_pct"].astype(float),
                                    price=lambda d: d["price_eur_h"].astype(float))
    st.dataframe(df[["scenario", "provider", "partner", "price_eur_h", "gross_profit_eur", "margin_6dp", "review",
                     "meets_25", "meets_32", "validator_status", "rationale_assessment"]],
                 hide_index=True, width="stretch")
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
    st.altair_chart(pts + rule, width="stretch")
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
        st.altair_chart(zoom + labels + rule, width="stretch")
    st.caption("All eight numeric hypotheses are valid and were recalculated by the engine. The assessment column "
               "paraphrases the evaluator's comparison of each AI rationale with the engine; the AI-written "
               "rationales themselves are not published.")
    for r in nrows:
        if r["rationale_contradicted"]:
            st.error(f"{r['scenario'].title()} · {r['provider']} · {r['partner']} @ EUR {r['price_eur_h']}: free-text "
                     "rationale contradicted by the engine; the numeric hypothesis remains valid.")


def t_defects(sc, pv) -> None:
    st.markdown("**Defects with corrective actions** (Chord D1–D9 from the v0.2 adversarial report; Overture D1–D6 "
                "from regression-test titles)")
    st.dataframe(pd.DataFrame(B["defects"])[["id", "severity", "status", "finding", "evidence"]],
                 hide_index=True, width="stretch")
    st.markdown("**Limitations, findings and assurance evidence** (curated; every quote verified at build time)")
    st.dataframe(pd.DataFrame([{"id": e["id"], "area": e["area"], "type": e["type"], "status": e["status"],
                                "severity": e["severity"], "title": e["title"],
                                "citations": "✓ verified" if e["citations_verified"] else "✗ not verified"}
                               for e in B["register"]]), hide_index=True, width="stretch")
    with st.expander("Show verbatim citations"):
        for e in B["register"]:
            for c in e["citations"]:
                st.text(f"{e['id']} [{c['source']} · {c['check']}] {c['quote']}")
    st.markdown("**Data limitations.** Nine recorded responses, one per provider per scenario; Austria answers are "
                "replacement runs; model settings differed; the qualitative evaluator is also an evaluated provider. "
                "The model-written explanations are not published here, only the evaluator's assessment of them.")


def t_provenance(sc, pv) -> None:
    st.markdown(f"**Public evidence file** `{MAN['public_evidence']['file']}` · SHA-256 "
                f"`{MAN['public_evidence']['sha256']}` · verified on load")
    st.caption(MAN["derivation"] + " " + MAN["historical_note"])
    st.dataframe(pd.DataFrame(MAN["sources"]), hide_index=True, width="stretch")
    with st.expander("Not included in the public edition"):
        for x in MAN["excluded_from_public_edition"]:
            st.markdown(f"- {x}")
    c = st.columns(2)
    c[0].download_button("Download executive summary (Markdown)", V.export_markdown(B, MAN),
                         file_name="soundcheck_executive_evidence_public.md", mime="text/markdown")
    c[1].download_button("Download evidence (JSON)", V.export_json(B, MAN),
                         file_name="soundcheck_executive_evidence_public.json", mime="application/json")


SECTIONS = [t_overview, t_regression, t_adversarial, t_comparison, t_qualitative, t_negotiation, t_defects,
            t_provenance]

# ================================================================ page
view = st.radio("Workspace", ["Guided example", "Full dashboard"], horizontal=True, key="view")
if view == "Guided example":
    guided()
else:
    st.markdown('<div id="dashboard"></div>', unsafe_allow_html=True)
    if ss.get("origin") == "guided":
        st.button("← Back to the guided example", on_click=_back_to_guided, key="back_guided")
    st.subheader("Explore the evaluation evidence")
    topic = st.selectbox("What would you like to inspect?", TOPICS, key="topic")
    question, interpretation = GUIDES[topic]
    st.markdown(f"**{question}**")
    st.write(interpretation)
    sc, pv = B["scenarios"], B["providers"]
    if topic in FILTERED:
        ss.setdefault("f_sc", list(B["scenarios"]))
        ss.setdefault("f_pv", list(B["providers"]))
        with st.expander("Filter scenarios and models", expanded=True):
            sc = st.multiselect("Scenario", B["scenarios"], format_func=str.title, key="f_sc")
            pv = st.multiselect("Provider", B["providers"], key="f_pv")
    SECTIONS[TOPICS.index(topic)](sc, pv)

# Scroll to the origin of a drill or its return (presentation only; runs once per navigation).
anchor = ss.pop("_scroll", None)
if anchor:
    st.html(f"""<script>
(function () {{
  var tries = 0, last = null;
  function step() {{
    var el = document.getElementById("{anchor}");
    var top = el ? el.getBoundingClientRect().top + window.scrollY : null;
    if (el && top === last) {{ el.scrollIntoView({{block: "start"}}); return; }}
    last = top;
    if (++tries < 30) setTimeout(step, 120);
  }}
  setTimeout(step, 120);
}})();
</script>""", unsafe_allow_javascript=True)
