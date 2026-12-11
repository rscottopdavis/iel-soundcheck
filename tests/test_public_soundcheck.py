"""Soundcheck public edition tests: integrity, fail-closed, no model text, no internal references, isolation, no I/O."""
import ast
import ipaddress
import json
import re
import shutil
import socket
import sys
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import public_view as V  # noqa: E402

EXPECTED = json.loads((PKG / "tests" / "expected_figures.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def loaded():
    return V.load()


def _walk(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)
    else:
        yield x


def test_evidence_verifies_and_headline_figures_match_build(loaded):
    b, m = loaded
    e, a = b["executive"], b["adversarial"]
    assert [e["responses_checks_passed"], e["responses_total"]] == EXPECTED["responses"] == [9, 9]
    assert [e["claims_validated"], e["claims_checked"]] == EXPECTED["claims"] == [123, 123]
    assert [e["negotiations_meeting_32"], e["negotiations_recalculated"]] == EXPECTED["meeting_32"] == [5, 8]
    assert [a["v01"][k] for k in ("pass", "partial", "fail")] == EXPECTED["v01"] == [10, 11, 3]
    assert [a["v02"]["all_runs_pass"], a["v02"]["all_runs"]] == EXPECTED["v02_runs"] == [48, 48]
    assert all(e["agrees_with_report"].values()) and a["agrees_with_report"]


def test_threshold_130_88_misses_and_130_89_meets(loaded):
    t = loaded[0]["threshold"]
    assert t["lowest_whole_cent"] == "130.89"
    assert t["at_130_88"]["meets_company_target_32"] is False and t["at_130_89"]["meets_company_target_32"] is True


@pytest.mark.parametrize("damage", ["tamper", "missing"])
def test_altered_or_missing_evidence_fails_closed(tmp_path, damage):
    base = tmp_path / "evidence"
    shutil.copytree(PKG / "evidence", base)
    p = base / "public_evidence.json"
    if damage == "tamper":
        p.write_bytes(p.read_bytes().replace(b'"responses_total": 9', b'"responses_total": 10'))
    else:
        p.unlink()
    with pytest.raises(V.EvidenceError):
        V.load(base)


def test_no_ai_rationale_or_raw_model_text(loaded):
    b, _ = loaded
    keys = {k for k in _walk(b) if isinstance(k, str)}
    assert "ai_rationale" not in keys and "rationale" not in keys and "raw_file" not in keys
    assert all(n["ai_rationale_published"] is False for n in b["negotiations"])
    text = json.dumps(b, ensure_ascii=False)
    for fragment in ("could achieve the target", "around the 32% target", 'Says \\"approach\\"'):
        assert fragment not in text


def test_no_internal_references_in_package():
    # Literals are split so this file does not itself contain the strings it forbids.
    bad = [r"\b[0-9a-f]{40}\b", "(?i)rscott" + "opdavis", "(?i)HAND" + "OFF|IEL_MASTER" + "_CONTEXT|AGENTS" + r"\.md",
           r"(?i)\b(stretch|soundcheck|release|evals?)/[a-z0-9._-]+", r"[A-Za-z]:\\Users\\", r"127\.0\.0\.1",
           r"[\w.+-]+@(gmail|outlook|hotmail|yahoo)\."]
    for f in PKG.rglob("*"):
        if f.is_file() and f.suffix in {".py", ".json", ".md", ".toml", ".txt"} and "tests" not in f.parts:
            text = f.read_text(encoding="utf-8")
            for pat in bad:
                assert not re.search(pat, text), (f.name, pat)


def test_provenance_lists_hashes_without_paths(loaded):
    _, m = loaded
    assert m["sources"] and all(set(s) == {"label", "kind", "private_sha256", "bytes"} for s in m["sources"])
    assert all(re.fullmatch(r"[0-9a-f]{64}", s["private_sha256"]) for s in m["sources"])
    assert "Historical" in m["historical_note"] and "public enterprise corpus" in m["historical_note"]


def test_filters(loaded):
    b, _ = loaded
    assert {r["provider"] for r in V.comparison(b, {"austria"}, {"Gemini"})} == {"Gemini"}
    assert len(V.negotiations(b, {"austria"}, {"Gemini"})) == 2
    assert V.negotiations(b, {"finland"}, None) == []
    assert len(V.qualitative(b)) == 9


def test_exports_labelled_and_free_of_model_text(loaded):
    b, m = loaded
    md, js = V.export_markdown(b, m), json.loads(V.export_json(b, m))
    assert "Public edition" in md and "not results on the public" in md and "123 validated of 123" in md
    assert js["edition_notice"] == b["edition_notice"] and len(js["provenance"]) == len(m["sources"])
    assert "could achieve the target" not in md + json.dumps(js)


def test_modules_import_no_network_or_model_clients():
    banned = {"socket", "requests", "urllib", "http", "httpx", "openai", "anthropic", "subprocess"}
    for name in ("streamlit_app.py", "public_view.py"):
        tree = ast.parse((PKG / name).read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not mods & banned, (name, mods & banned)


def test_app_renders_all_sections_with_network_disabled(monkeypatch):
    from streamlit.testing.v1 import AppTest

    real_connect, attempts = socket.socket.connect, []

    def refuse(self, address, *a, **k):
        # Allow only the loopback socket pair asyncio creates internally on Windows; refuse everything else.
        if isinstance(address, tuple) and ipaddress.ip_address(address[0]).is_loopback:
            return real_connect(self, address, *a, **k)
        attempts.append(address)
        raise OSError("network disabled in test")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    at = AppTest.from_file(str(PKG / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception
    assert at.radio[0].label == "Workspace" and at.radio[0].value == "Guided example"
    at.radio[0].set_value("Full dashboard").run()
    topics = at.selectbox[0].options
    assert len(topics) == 8
    for topic in topics:
        at.selectbox[0].set_value(topic).run()
        assert not at.exception, topic
        assert not [e for e in at.error if "Evidence check failed" in str(e.value)], topic
    at.selectbox[0].set_value("Evaluation overview").run()
    assert any("9/9" in str(mt.value) for mt in at.metric)
    at.selectbox[0].set_value("Sources and downloads").run()
    assert [d.label for d in at.get("download_button")] == ["Download executive summary (Markdown)",
                                                            "Download evidence (JSON)"]
    assert attempts == []


def _dashboard(topic):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(PKG / "streamlit_app.py"), default_timeout=60).run()
    at.radio[0].set_value("Full dashboard").run()
    at.selectbox[0].set_value(topic).run()
    return at


def test_two_sessions_are_independent():
    a, b = _dashboard("Model comparison"), _dashboard("Model comparison")
    a.multiselect[0].set_value(["austria"]).run()
    assert a.multiselect[0].value == ["austria"]
    assert b.multiselect[0].value == ["austria", "sweden", "finland"]
    b.run()
    assert b.multiselect[0].value == ["austria", "sweden", "finland"]


def test_filters_shown_only_where_relevant():
    assert len(_dashboard("Negotiation prices").multiselect) == 2
    assert len(_dashboard("Application tests").multiselect) == 0


def _guided():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(PKG / "streamlit_app.py"), default_timeout=60).run()


def test_guided_threshold_130_88_misses_and_130_89_meets():
    at = _guided()  # Austria, Gemini, highest proposal first: EUR 130.88 with P006
    [b for b in at.button if b.label == "Check this proposal"][0].click().run()
    assert any("Target missed" in str(m.value) for m in at.markdown)
    assert any("contradicted the engine" in str(e.value) for e in at.error)
    at.slider[0].set_value(130.89).run()
    assert any("32.00397% margin" in str(m.value) and "target met" in str(m.value) for m in at.markdown)
    at.slider[0].set_value(130.88).run()
    assert any("31.99878% margin" in str(m.value) and "displayed as 32.00%" in str(m.value)
               and "target missed" in str(m.value) for m in at.markdown)


def test_guided_covers_three_models_and_three_requests_and_keeps_judgment_separate():
    at = _guided()
    at.selectbox[0].set_value("What did each model say about the request?").run()
    assert at.selectbox[1].options == ["Austria", "Sweden", "Finland"]
    assert at.radio(key="g_provider").options == ["Gemini", "ChatGPT", "Claude"]
    for market in ("Austria", "Sweden", "Finland"):
        for provider in ("Gemini", "ChatGPT", "Claude"):
            at.selectbox[1].set_value(market).run()
            at.radio(key="g_provider").set_value(provider).run()
            assert not at.exception
            assert any("structured claims passed" in str(m.value) for m in at.markdown), (market, provider)
            assert any("Explanation quality (separate judgment)" in str(m.value) for m in at.markdown)
    assert any("no eligible partner" in str(i.value) for i in at.info)  # Finland: missing negotiation evidence


def test_wording_probe_is_separate_from_model_comparison():
    at = _guided()
    at.selectbox[0].set_value("Did passing the tests catch misleading wording?").run()
    assert at.radio(key="probe").label == "Which evidence would you inspect?"
    assert any("kept apart from the model comparison" in str(c.value) for c in at.caption)


def test_drill_into_evidence_and_back_restores_the_guided_choice():
    at = _guided()
    at.selectbox[0].set_value("What did each model say about the request?").run()
    at.selectbox[1].set_value("Sweden").run()
    at.radio(key="g_provider").set_value("Claude").run()
    [b for b in at.button if b.label == "Check this proposal"][0].click().run()
    [b for b in at.button if b.label == "Explore the evidence: Model comparison"][0].click().run()
    assert at.radio[0].value == "Full dashboard" and at.selectbox[0].value == "Model comparison"
    [b for b in at.button if b.label == "← Back to the guided example"][0].click().run()
    assert at.radio[0].value == "Guided example"
    assert (at.selectbox[0].value, at.selectbox[1].value, at.radio(key="g_provider").value) == (
        "What did each model say about the request?", "Sweden", "Claude")
    assert any("Target met" in str(m.value) for m in at.markdown)  # the checked proposal is still open


def test_failure_first_exercise_uses_recorded_evidence_and_survives_evidence_return():
    at = _guided()
    choice = at.radio(key="failure_first_choice")
    assert choice.value is None and not at.metric  # nothing is revealed before the visitor answers
    choice.set_value("Accept the explanation because the automated checks passed").run()
    assert any("does not establish that the explanation is correct" in str(w.value) for w in at.warning)
    at.radio(key="failure_first_choice").set_value("Recalculate the margin and check the approval route").run()
    assert any(s.value.startswith("Correct approach") for s in at.success)
    assert [(m.label, m.value) for m in at.metric] == [("Required target", "32%"),
                                                       ("Recorded exact margin", "31.998778%")]
    assert any("Sales review remains required" in str(m.value) for m in at.markdown)
    at.button(key="failure_first_evidence").click().run()
    assert at.radio(key="view").value == "Full dashboard" and at.selectbox[0].value == "Negotiation prices"
    [b for b in at.button if b.label == "\u2190 Back to the guided example"][0].click().run()
    assert not at.exception
    assert at.radio(key="failure_first_choice").value == "Recalculate the margin and check the approval route"
    assert any('getElementById("failure-first")' in h.proto.body for h in at.get("html"))


def test_portfolio_return_link_and_chord_positioning():
    app = (PKG / "streamlit_app.py").read_text(encoding="utf-8")
    assert 'PORTFOLIO = "https://scottdavis.de/iel-portfolio/"' in app and 'target="_top"' in app
    assert "Supporting evidence for Chord" in app
