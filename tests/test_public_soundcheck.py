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
    assert len(at.tabs) == 8
    assert any("9/9" in str(mt.value) for mt in at.metric)
    assert not [e for e in at.error if "Evidence check failed" in str(e.value)]
    assert attempts == []


def test_two_sessions_are_independent():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(PKG / "streamlit_app.py"), default_timeout=60).run()
    b = AppTest.from_file(str(PKG / "streamlit_app.py"), default_timeout=60).run()
    a.sidebar.multiselect[0].set_value(["austria"]).run()
    assert a.sidebar.multiselect[0].value == ["austria"]
    assert b.sidebar.multiselect[0].value == ["austria", "sweden", "finland"]
    b.run()
    assert b.sidebar.multiselect[0].value == ["austria", "sweden", "finland"]
