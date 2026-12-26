"""Streamlit UI tests: drive the real app.py headlessly, including random clicking."""

import random

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from backend.rag.pipeline import RAGPipeline
from frontend import streamlit_app
from tests.conftest import APT44, PDFS, ROOT


class Upload:
    """Stand-in for the browser's uploaded file (AppTest cannot attach files)."""

    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


@pytest.fixture
def uploads(monkeypatch):
    files = []
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: files)
    return files


@pytest.fixture
def app(comps, monkeypatch, uploads):
    monkeypatch.setattr(streamlit_app, "build_components", lambda: comps)
    st.cache_resource.clear()
    yield AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    st.cache_resource.clear()


def click(app, label):
    button = next(b for b in app.button if label in b.label)
    button.click().run()
    assert not app.exception, app.exception
    return app


def text(app):
    return "\n".join(
        str(e.value)
        for group in (app.markdown, app.caption, app.info, app.success, app.warning, app.error)
        for e in group
    )


def test_empty_app(app):
    assert not app.exception
    assert "No documents loaded" in text(app)
    assert "Choose a file" in text(click(app, "Process"))


def test_upload_outcome_stays_visible(app, uploads):
    uploads[:] = [
        Upload(APT44, (PDFS / APT44).read_bytes()),
        Upload("broken.pdf", b"junk"),
        Upload("empty.txt", b""),
    ]
    out = text(click(app, "Process"))
    assert [len(app.success), len(app.error)] == [1, 2]
    assert "damaged" in out and "No readable text" in out
    assert "1 docs" in out
    click(app, "Process")
    assert "already indexed" in app.warning[0].value


def test_chat_shows_answer_sources_and_history(app, loaded, llm):
    app.run()
    app.chat_input[0].set_value("What did APT44 deploy?").run()
    assert not app.exception
    assert [m.name for m in app.chat_message] == ["user", "assistant"]
    assert "ViperRAT" in app.chat_message[1].markdown[0].value
    assert "Confidence" in text(app)
    click(app, "Malware & Actors")
    assert len(app.chat_message) == 4
    assert [m.role for m in llm.calls[-1]] == ["system", "user", "assistant", "user"]


def test_retrieval_controls_reach_the_pipeline(app, loaded, monkeypatch):
    seen = {}
    original = RAGPipeline.stream

    def spy(self, *args, **kwargs):
        seen.update(kwargs)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(RAGPipeline, "stream", spy)
    app.run()
    app.slider(key="top_k").set_value(3)
    app.toggle(key="hybrid_enabled").set_value(False)
    app.toggle(key="reranker_enabled").set_value(False)
    app.chat_input[0].set_value("APT44").run()
    assert seen == {"top_k": 3, "use_hybrid": False, "use_reranker": False}


def test_llm_outage_is_explained_in_chat(app, loaded, llm):
    llm.reply, llm.error = "", "404 model retired"
    app.run()
    app.chat_input[0].set_value("What is CVE-2025-8891?").run()
    assert "404 model retired" in app.chat_message[1].markdown[0].value
    assert "🔴" in text(app)


def test_summary_survives_a_rerun(app, loaded, llm):
    llm.reply = "## Brief\nransom of $5M to $10M"
    click(app.run(), "Generate AI Summary")
    assert "Brief" in text(app)
    app.run()  # what clicking the download button does
    assert r"\$5M to \$10M" in text(app)


def test_ioc_and_graph_tabs(app, loaded):
    click(app.run(), "Extract from All Documents")
    metrics = {m.label: m.value for m in app.metric}
    assert int(metrics["Threat Actors"]) >= 5 and int(metrics["Threat Nodes"]) > 20
    before = metrics["Relationships"]
    click(app, "Extract from All Documents")
    assert {m.label: m.value for m in app.metric}["Relationships"] == before


def test_question_in_the_ioc_box_points_to_chat_and_keeps_results(app, loaded):
    click(app.run(), "Extract from All Documents")
    before = {m.label: m.value for m in app.metric}
    app.text_area(key="custom_ioc_text").set_value("what is the overall report stating")
    click(app, "Analyze Text")
    assert "Threat Chat" in app.warning[0].value
    assert {m.label: m.value for m in app.metric} == before
    app.text_area(key="custom_ioc_text").set_value("beacon to evil[.]com")
    click(app, "Analyze Text")
    assert not app.warning
    assert {m.label: m.value for m in app.metric}["Total Indicators"] == "1"


def test_untrusted_text_is_escaped(app, comps):
    evil = b"APT28 path /tmp/<img/src=x/onerror=alert(1)> ![x](http://evil.example/p.png) **b**"
    comps.doc_service.ingest_file(evil, "<script>alert(1)</script>.txt")
    app.run()
    app.chat_input[0].set_value("path").run()
    click(app, "Extract from All Documents")
    html_blocks = "\n".join(
        m.value for m in app.markdown if m.allow_html and "<style>" not in m.value
    )
    assert "<script" not in html_blocks and "<img" not in html_blocks


def test_clear_db_resets_every_tab(app, loaded):
    app.run()
    app.chat_input[0].set_value("APT44").run()
    click(app, "Extract from All Documents")
    click(app, "Generate AI Summary")
    out = text(click(app, "Clear DB"))
    assert "Database cleared" in out and "No documents loaded" in out
    assert not app.chat_message
    assert {m.label: m.value for m in app.metric}["Total Knowledge Nodes"] == "0"


@pytest.mark.parametrize("seed", range(4))
def test_monkey(app, uploads, llm, seed):
    """Random clicking, typing and uploading must never raise."""
    rng = random.Random(seed)
    pdfs = sorted(PDFS.glob("*.pdf"))
    junk = [
        "",
        " ",
        "a" * 3000,
        "💥 $x$ `",
        "<script>",
        "'; DROP TABLE",
        "[](){}*_#",
        "\\",
        "(((((",
    ]
    log = []
    for _ in range(25):
        action = rng.choice(
            ["button", "button", "chat", "slider", "toggle", "text", "upload", "llm"]
        )
        if action == "button":
            target = rng.choice(app.button)
            log.append(target.label)
            target.click()
        elif action == "chat" and app.chat_input:
            app.chat_input[0].set_value(rng.choice([*junk, "What is APT44?"]))
        elif action == "slider":
            slider = rng.choice(app.slider)
            slider.set_value(rng.randint(int(slider.min), int(slider.max)))
        elif action == "toggle":
            toggle = rng.choice(app.toggle)
            toggle.set_value(not toggle.value)
        elif action == "text":
            rng.choice([*app.text_input, *app.text_area]).set_value(rng.choice(junk))
        elif action == "upload":
            pdf = rng.choice(pdfs)
            uploads[:] = [
                Upload(pdf.name, pdf.read_bytes()),
                Upload(rng.choice(["x.txt", "x.pdf", "x.md"]), rng.randbytes(rng.randint(0, 400))),
            ]
        else:
            llm.reply, llm.error = rng.choice([("fine answer", ""), ("", "boom"), ("part", "cut")])
        log.append(action)
        app.run()
        assert not app.exception, (log, app.exception)
