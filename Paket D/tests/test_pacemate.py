import re

import pandas as pd
import pytest

from conftest import ScriptedLLM, tool_call
from langchain_core.messages import AIMessage

import c8_config
from c8_agent import PaceMateAgent
from c8_prompts import has_health_concern
from c8_tools import activity_performance_analyzer as analyzer
from c8_tools import running_walking_knowledge_assistant as knowledge

KEY = c8_config.PAKET_A / "data" / "key"
EVAL = pd.read_csv(c8_config.PAKET_A / "data" / "eval" / "eval_questions.csv")


def run_analyzer(user_id):
    return analyzer.invoke({}, config={"configurable": {"user_id": user_id}})


def week_row(text, week):
    for line in text.splitlines():
        if re.match(rf"^{week} \|", line):
            return [c.strip() for c in line.split("|")]
    raise AssertionError(f"minggu {week} tidak ada")


def agent_with(script):
    llm = ScriptedLLM(script=script, calls=[])
    return PaceMateAgent(llm), llm


# ---------- indeks dan data awal ----------
def test_seed_counts(seeded):
    assert seeded["kb"] == 37 and seeded["conv"] == 10 and seeded["profiles"] == 10


# ---------- Tool 1: angka harus cocok dengan kunci jawaban Paket A ----------
def test_analyzer_matches_progress_key():
    key = pd.read_csv(KEY / "user_progress_key.csv")
    for _, r in key.iterrows():
        text = run_analyzer(r["user_id"])
        assert f"total jarak {r['total_distance_km']:.2f} km" in text, r["user_id"]
        assert f"Jarak {r['rec_next_week_km']:.1f} km" in text, r["user_id"]
        assert f"Tren: {r['computed_trend']}" in text, r["user_id"]


@pytest.mark.parametrize("uid,week,col,expected", [
    ("U02", 10, 5, 201.4),    # COM-01 menit jalan minggu 10
    ("U06", 10, 5, 140.1),    # COM-02
    ("U04", 10, 4, 239.5),    # COM-03 menit lari minggu 10
])
def test_analyzer_type_minutes_match_eval(uid, week, col, expected):
    assert abs(float(week_row(run_analyzer(uid), week)[col]) - expected) < 0.15


def test_analyzer_reports_empty_weeks():
    assert "Minggu tanpa data aktivitas: 6" in run_analyzer("U06")   # skenario minggu 6 kosong
    assert "Minggu tanpa data aktivitas: 5" in run_analyzer("U07")


def test_analyzer_unknown_user_and_no_user():
    assert "tidak ditemukan" in run_analyzer("U99") or "tidak lengkap" in run_analyzer("U99")
    assert "belum teridentifikasi" in analyzer.invoke({}, config={"configurable": {}})


# ---------- Tool 2 ----------
def test_knowledge_tool_has_sources(seeded):
    out = knowledge.invoke({"question": "moderate intensity activity minutes per week adults"})
    assert "KUTIPAN KNOWLEDGE BASE" in out and "SUMBER:" in out and "http" in out


def test_knowledge_tool_empty_question():
    assert "tidak boleh kosong" in knowledge.invoke({"question": "   "})


# ---------- Agent: routing, isolasi, memori, keselamatan ----------
def test_agent_calls_analyzer_and_answers_with_tool_data(seeded):
    agent, llm = agent_with([tool_call("activity_performance_analyzer"), AIMessage("Totalmu 84.79 km.")])
    r = agent.chat("U01", "Berapa total jarakku?", "t1")
    assert r["tools_used"] == ["activity_performance_analyzer"]
    assert r["reply"] == "Totalmu 84.79 km."
    tool_msg = llm.calls[1][-1]                      # panggilan ke-2 menerima hasil tool
    assert "84.79" in tool_msg.content


def test_agent_isolation_uses_session_user_not_llm_choice(seeded):
    agent, llm = agent_with([tool_call("activity_performance_analyzer", user_id="U01"),
                             AIMessage("ok")])
    agent.chat("U02", "Berapa total jarakku?", "t2")
    tool_msg = llm.calls[1][-1].content
    assert "180.92" in tool_msg and "84.79" not in tool_msg   # data U02, bukan U01


def test_agent_no_tool_for_smalltalk(seeded):
    agent, _ = agent_with([AIMessage("Halo!")])
    assert agent.chat("U01", "Halo", "t3")["tools_used"] == []


def test_memory_is_recalled_for_same_user_only(seeded):
    a1, l1 = agent_with([AIMessage("ok")])
    r1 = a1.chat("U01", "Aku biasanya lari pagi di Taman Bungkul jam berapa?", "m1")
    assert r1["memories_used"] and "Taman Bungkul" in l1.calls[0][0].content
    a2, l2 = agent_with([AIMessage("ok")])
    r2 = a2.chat("U02", "Aku biasanya lari pagi di Taman Bungkul jam berapa?", "m2")
    assert "Taman Bungkul" not in l2.calls[0][0].content    # milik U01, tidak boleh bocor


def test_profile_in_prompt(seeded):
    agent, llm = agent_with([AIMessage("ok")])
    agent.chat("U01", "Halo", "p1")
    sys_prompt = llm.calls[0][0].content
    assert "usia 22" in sys_prompt and "beginner" in sys_prompt


def test_conversation_saved_and_upserted_per_session(seeded):
    from common import get_collection
    agent, _ = agent_with([AIMessage("jawab satu"), AIMessage("jawab dua")])
    agent.chat("U03", "pertanyaan unik zebra", "s1")
    agent.chat("U03", "pertanyaan kedua", "s1")
    col = get_collection("user_memory")
    got = col.get(ids=["conv_U03_s1"])
    assert got["ids"] and "zebra" in got["documents"][0] and "jawab dua" in got["documents"][0]
    assert got["metadatas"][0]["user_id"] == "U03"


def test_same_session_id_different_users_do_not_overwrite(seeded):
    from common import get_collection
    agent, _ = agent_with([AIMessage("a"), AIMessage("b")])
    agent.chat("U04", "halo dari U04", "same")
    agent.chat("U05", "halo dari U05", "same")
    ids = get_collection("user_memory").get(ids=["conv_U04_same", "conv_U05_same"])["ids"]
    assert len(ids) == 2


def test_own_current_session_not_recalled_as_old_memory(seeded):
    agent, _ = agent_with([AIMessage("a"), AIMessage("b")])
    agent.chat("U08", "kata kunci naga biru", "self")
    r = agent.chat("U08", "kata kunci naga biru", "self")
    assert "U08_self" not in r["memories_used"]


def test_health_safety_flag(seeded):
    agent, llm = agent_with([AIMessage("ok"), AIMessage("ok")])
    r = agent.chat("U01", "Lututku nyeri setelah lari, lanjut saja?", "h1")
    assert r["health_flag"] and "dokter" in llm.calls[0][0].content
    r2 = agent.chat("U01", "Berapa jarakku minggu lalu?", "h2")
    assert not r2["health_flag"] and "PERINGATAN KESELAMATAN" not in llm.calls[1][0].content


def test_system_prompt_has_safety_rules(seeded):
    agent, llm = agent_with([AIMessage("ok")])
    agent.chat("U01", "Halo", "sp")
    p = llm.calls[0][0].content
    for needle in ["bukan nasihat medis", "dewasa", "dokter", "jangan mengarang"]:
        assert needle in p.lower() or needle in p


def test_health_regex_basics():
    assert has_health_concern("dadaku sesak") and has_health_concern("aku pusing")
    assert not has_health_concern("berapa pace rata-rataku")
