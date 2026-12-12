"""Uji aplikasi Streamlit tanpa browser dan tanpa LLM asli (AppTest + LLM palsu)."""
from pathlib import Path

import pytest
import streamlit as st
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

import e_backend as eb
from conftest import ScriptedLLM, tool_call

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture()
def make_app(monkeypatch, index_ready):
    """Bangun AppTest dengan agent palsu. script: daftar jawaban LLM palsu."""
    def _make(script=None):
        from c8_agent import PaceMateAgent
        llm = ScriptedLLM(script=script or [AIMessage("Halo!")] * 5, calls=[])
        monkeypatch.setattr(eb, "build_agent", lambda: PaceMateAgent(llm))
        st.cache_resource.clear()
        at = AppTest.from_file(APP, default_timeout=60)
        at.run()
        return at, llm
    yield _make
    st.cache_resource.clear()
    eb.Workspace().reset().activate()   # workspace uji kembali ke data contoh


def test_app_loads_with_four_tabs_and_summary(make_app):
    at, _ = make_app()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["📁 Profil & Data", "📊 Ringkasan Aktivitas",
                                           "🧠 Analisis & Rekomendasi", "💬 Chatbot"]
    opts = at.sidebar.selectbox[0].options
    assert opts[0].startswith("U01 ·") and opts[-1] == "➕ Pengguna baru"
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Total sesi"] == "26" and metrics["Total jarak"] == "84.79 km"
    assert "Jarak" in metrics and metrics["Jarak"] == "11.1 km"          # rekomendasi target U01 (kunci Paket A)


def test_switching_user_changes_numbers(make_app):
    at, _ = make_app()
    at.sidebar.selectbox[0].select(at.sidebar.selectbox[0].options[1]).run()   # U02
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Total sesi"] == "49"


def test_chat_roundtrip_shows_reply_tools_and_memory(make_app):
    at, llm = make_app([tool_call("running_walking_knowledge_assistant", question="pemanasan"),
                        AIMessage("Pemanasan: jalan kaki 5 menit.")])
    at.chat_input[0].set_value("Bagaimana pemanasan sebelum lari?").run()
    assert not at.exception
    texts = [m.markdown[0].value for m in at.chat_message if m.markdown]
    assert texts[0] == "Bagaimana pemanasan sebelum lari?"
    assert texts[1] == "Pemanasan: jalan kaki 5 menit."
    caps = [c.value for c in at.caption]
    assert any("running_walking_knowledge_assistant" in c for c in caps)
    # pesan kedua di sesi yang sama: riwayat tetap tampil, LLM menerima pesan sebelumnya
    at.chat_input[0].set_value("Terima kasih").run()
    assert len([m for m in at.chat_message]) == 4


def test_health_message_shows_doctor_warning(make_app):
    at, _ = make_app([AIMessage("Sebaiknya periksa ke dokter dulu.")])
    at.chat_input[0].set_value("Dadaku nyeri saat lari").run()
    assert any("keluhan kesehatan" in w.value for w in at.warning)


def test_new_conversation_button_resets_view(make_app):
    at, _ = make_app()
    at.chat_input[0].set_value("Halo").run()
    assert len(at.chat_message) == 2
    [b for b in at.sidebar.button if "Percakapan baru" in b.label][0].click().run()
    assert len(at.chat_message) == 0


def test_chat_error_is_shown_not_crashed(make_app, monkeypatch):
    at, _ = make_app()
    def boom():
        raise RuntimeError("LLM_MODEL belum diatur.")
    monkeypatch.setattr(eb, "build_agent", boom)
    st.cache_resource.clear()
    at.chat_input[0].set_value("Halo").run()
    assert not at.exception
    assert any("LLM_MODEL belum diatur" in e.value for e in at.error)


def test_create_new_user_via_form(make_app):
    at, _ = make_app()
    at.sidebar.selectbox[0].select("➕ Pengguna baru").run()
    at.text_input[0].set_value("Tes Baru")
    at.text_input[1].set_value("menjaga kebugaran")
    [b for b in at.button if b.label == "Simpan profil"][0].click().run()
    assert not at.exception
    assert at.sidebar.selectbox[0].value.startswith("U11 · Tes Baru")
    assert any("U11" in s.value for s in at.success)
    # belum ada aktivitas -> tab ringkasan menampilkan petunjuk, bukan error
    assert any("Belum ada data aktivitas" in i.value for i in at.info)


def test_new_user_under_18_rejected(make_app):
    at, _ = make_app()
    at.sidebar.selectbox[0].select("➕ Pengguna baru").run()
    at.text_input[0].set_value("Anak")
    at.text_input[1].set_value("sehat")
    at.number_input[0].set_value(15)
    [b for b in at.button if b.label == "Simpan profil"][0].click().run()
    assert any("dewasa" in e.value for e in at.error)
    assert eb.Workspace().get_user("U11") is None
