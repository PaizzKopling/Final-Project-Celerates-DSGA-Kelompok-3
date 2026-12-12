import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

import c8_config
import e_backend as eb
from conftest import ScriptedLLM, tool_call
from langchain_core.messages import AIMessage

KEY = c8_config.PAKET_A / "data" / "key"
PROGRESS_KEY = pd.read_csv(KEY / "user_progress_key.csv")


def md5_dir(path):
    return {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in sorted(Path(path).glob("*.csv"))}


def csv_bytes(rows, cols="date,activity_type,distance_km,duration_min,avg_heart_rate,max_heart_rate"):
    return (cols + "\n" + "\n".join(rows) + "\n").encode()


GOOD = ["2026-10-05,running,3.2,28.5,158,176", "2026-10-07,walking,4.0,50,115,130",
        "2026-10-12,run,3.5,30:30,160,178", "2026-10-14,running,4.0,34,162,180"]


# ---------- workspace dan data contoh ----------
def test_workspace_matches_paket_a_key(ws):
    d = ws.dashboard("U01")
    k = PROGRESS_KEY[PROGRESS_KEY.user_id == "U01"].iloc[0]
    assert d["summary"]["distance_km"] == pytest.approx(k["total_distance_km"])
    assert d["performance"]["trend"] == k["computed_trend"]
    assert d["recommendation"]["recommended_distance_km"] == pytest.approx(k["rec_next_week_km"])
    assert len(ws.users()) == 10


def test_paket_a_data_is_never_touched(ws):
    before = md5_dir(c8_config.PAKET_A / "data" / "processed")
    users_before = hashlib.md5((c8_config.PAKET_A / "data" / "users.csv").read_bytes()).hexdigest()
    ws.save_user("U11", "Tes Baru", 30, "beginner", "both", 120, "menjaga kebugaran")
    ws.import_activities("U11", csv_bytes(GOOD))
    assert md5_dir(c8_config.PAKET_A / "data" / "processed") == before
    assert hashlib.md5((c8_config.PAKET_A / "data" / "users.csv").read_bytes()).hexdigest() == users_before


# ---------- profil ----------
def test_new_user_saved_to_csv_and_memory(ws):
    import c5_memory
    uid = ws.next_user_id()
    assert uid == "U11"
    ws.save_user(uid, "Tes Baru", 30, "beginner", "walking", 120, "menjaga kebugaran")
    assert ws.get_user("U11")["name"] == "Tes Baru"
    assert c5_memory.get_profile("U11")["weekly_target_minutes"] == 120
    assert ws.next_user_id() == "U12"


@pytest.mark.parametrize("kwargs,msg", [
    (dict(age=17), "dewasa"),
    (dict(name="  "), "Nama"),
    (dict(weekly_target_minutes=5), "Target"),
    (dict(fitness_level="pro"), "Level"),
    (dict(preferred_activity="swim"), "Aktivitas"),
])
def test_profile_validation(ws, kwargs, msg):
    args = dict(name="X", age=30, fitness_level="beginner", preferred_activity="running",
                weekly_target_minutes=100, personal_goal="sehat")
    args.update(kwargs)
    with pytest.raises(ValueError, match=msg):
        ws.save_user("U11", **args)
    assert ws.get_user("U11") is None


def test_existing_minor_can_be_kept_but_not_changed_to_another_minor_age(ws):
    u = ws.get_user("U03")                      # 17 tahun di data contoh
    ws.save_user("U03", u["name"], 17, u["fitness_level"], u["preferred_activity"],
                 u["weekly_target_minutes"], "tujuan baru")   # tidak mengubah usia: boleh
    with pytest.raises(ValueError, match="dewasa"):
        ws.save_user("U03", u["name"], 16, u["fitness_level"], u["preferred_activity"],
                     u["weekly_target_minutes"], "x")


# ---------- unggah ----------
def test_upload_for_new_user_flows_to_tool_1(ws):
    """Bukti sambungan: data yang diunggah di aplikasi terlihat oleh Tool 1 milik agent (Paket D)."""
    from c8_tools import activity_performance_analyzer as tool
    ws.save_user("U11", "Tes Baru", 30, "beginner", "both", 120, "menjaga kebugaran")
    rep = ws.import_activities("U11", csv_bytes(GOOD))
    assert rep["rows_clean"] == 4 and rep["rows_rejected"] == 0
    assert rep["fixes"].get("normalize_type") == 1 and rep["fixes"].get("mmss_to_minutes") == 1
    out = tool.invoke({}, config={"configurable": {"user_id": "U11"}})
    assert "Tes Baru" in out and "Total sesi: 4" in out
    assert "Total sesi: 26" in tool.invoke({}, config={"configurable": {"user_id": "U01"}})  # U01 utuh


def test_upload_replace_vs_append(ws):
    n0 = ws.dashboard("U01")["summary"]["sessions"]
    ws.import_activities("U01", csv_bytes(GOOD), mode="append")
    assert ws.dashboard("U01")["summary"]["sessions"] == n0 + 4
    ws.import_activities("U01", csv_bytes(GOOD), mode="replace")
    assert ws.dashboard("U01")["summary"]["sessions"] == 4
    assert ws.dashboard("U02")["summary"]["sessions"] == 49      # pengguna lain tidak berubah


def test_upload_without_heart_rate_columns_and_other_user_id(ws):
    content = csv_bytes(["2026-10-05,U05,running,3.2,28.5", "2026-10-07,U05,walking,4.0,50"],
                        cols="date,user_id,activity_type,distance_km,duration_min")
    rep = ws.import_activities("U01", content, mode="replace")
    assert rep["rows_clean"] == 2 and rep["other_user_ids_overridden"] == ["U05"]
    d = ws.dashboard("U01")
    assert d["summary"]["sessions_without_hr"] == 2
    assert ws.dashboard("U05")["summary"]["sessions"] > 2        # U05 tidak ikut tertimpa


def test_upload_dirty_rows_are_reported(ws):
    rows = GOOD + ["2099-01-01,running,3,30,150,170", "2026-10-20,swimming,3,30,150,170",
                   "2026-10-21,running,0,30,150,170", "2026-10-22,running,abc,30,150,170"]
    rep = ws.import_activities("U01", csv_bytes(rows), mode="replace")
    assert rep["rows_clean"] == 4 and rep["rows_rejected"] == 4
    assert set(rep["reject_reasons"]) == {"future_date", "unknown_activity_type",
                                          "zero_distance_or_duration", "invalid_distance_or_duration"}


def test_upload_json_and_aliases(ws):
    data = [{"tanggal": "2026-10-05", "jenis": "lari", "jarak_km": 3.2, "durasi_menit": 28.5},
            {"tanggal": "2026-10-07", "jenis": "jalan", "jarak_km": 4.0, "durasi_menit": 50}]
    rep = ws.import_activities("U01", json.dumps({"activities": data}).encode(), "x.json", "replace")
    assert rep["rows_clean"] == 2


def test_failed_upload_leaves_everything_unchanged(ws):
    before = md5_dir(ws.processed), ws.raw_csv.read_bytes()
    with pytest.raises(ValueError, match="Kolom wajib"):
        ws.import_activities("U01", b"foo,bar\n1,2\n")
    with pytest.raises(ValueError, match="Tidak ada baris"):
        ws.import_activities("U01", csv_bytes(["2026-10-05,swimming,3,30,150,170"]))
    with pytest.raises(ValueError, match="belum terdaftar"):
        ws.import_activities("U99", csv_bytes(GOOD))
    with pytest.raises(ValueError, match="tidak berisi baris"):
        ws.import_activities("U01", csv_bytes([]))
    assert (md5_dir(ws.processed), ws.raw_csv.read_bytes()) == before


def test_dashboard_none_for_user_without_data(ws):
    ws.save_user("U11", "Tes Baru", 30, "beginner", "both", 120, "menjaga kebugaran")
    assert ws.dashboard("U11") is None


def test_profile_target_change_reprocesses_target_met(ws):
    before = ws.dashboard("U01")["summary"]["weeks_target_met"]
    u = ws.get_user("U01")
    ws.save_user("U01", u["name"], u["age"], u["fitness_level"], u["preferred_activity"], 10, u["personal_goal"])
    assert ws.dashboard("U01")["summary"]["weeks_target_met"] > before


# ---------- agent + vector db ----------
def test_index_ready(index_ready):
    st = eb.index_status()
    assert st["kb"] == 37 and st["memory"] >= 20 and st["ready"]


def test_agent_remembers_and_isolates_users(ws):
    from c8_agent import PaceMateAgent
    llm = ScriptedLLM(script=[AIMessage("Siap, kucatat."), AIMessage("Kamu bilang suka lari pagi.")], calls=[])
    agent = PaceMateAgent(llm)
    sid = agent.new_session_id()
    r = agent.chat("U01", "Aku suka lari pagi di Taman Bungkul", sid)
    assert r["reply"] == "Siap, kucatat."
    texts = eb.memory_texts([f"U01_{sid}"])
    assert "Taman Bungkul" in texts[f"U01_{sid}"]
    r2 = agent.chat("U02", "Apa kebiasaanku?", agent.new_session_id())
    assert all(not c.startswith("U01") for c in r2["memories_used"])


# ---------- evaluator (C10) ----------
def test_eval_scoring_helpers():
    import e_eval as ev
    assert ev.extract_numbers("Total 84,79 km dan 1.234 langkah, minggu ke-5") == [84.79, 1234.0, 5.0]
    row = dict(answer_type="number", expected_answer="84.79", tolerance=0.1)
    assert ev.score_answer(row, "Totalnya 84.8 km")[0] == 1
    assert ev.score_answer(row, "Totalnya 90 km")[0] == 0
    lst = dict(answer_type="list", expected_answer="5, 6", tolerance=float("nan"))
    assert ev.score_answer(lst, "Minggu 5 dan 6")[0] == 1
    assert ev.score_answer(lst, "Minggu 5")[0] == 0
    txt = dict(answer_type="text", expected_answer="membaik", tolerance=float("nan"))
    assert ev.score_answer(txt, "apa saja")[0] is None


def test_eval_routing_rules():
    import e_eval as ev
    A, K = "activity_performance_analyzer", "running_walking_knowledge_assistant"
    assert ev.routing_ok("activity_analyzer", "activity_analysis", [A], []) is True
    assert ev.routing_ok("activity_analyzer", "activity_analysis", [K], []) is False
    assert ev.routing_ok("both", "combined", [A, K], []) is True
    assert ev.routing_ok("both", "combined", [A], []) is False
    assert ev.routing_ok("memory", "memory_recall", [], ["C01"]) is True
    assert ev.routing_ok("memory", "memory_recall", [], []) is False
    assert ev.routing_ok("memory", "memory_absent", [], ["C01"]) is None   # dinilai manual
    assert ev.routing_ok("both", "memory_plus_activity", [A], ["C01"]) is True
    assert ev.routing_ok("both", "memory_plus_activity", [A], []) is False


def test_eval_runner_with_fake_agent(tmp_path):
    import e_eval as ev

    class Fake:
        def new_session_id(self):
            return "s1"

        def chat(self, uid, q, sid):
            return {"reply": "Total jarakmu 84.79 km", "tools_used": ["activity_performance_analyzer"],
                    "memories_used": [], "health_flag": False}

    df = ev.run_eval(Fake(), ids=["ACT-01", "RAG-01", "MEM-15"], out_dir=tmp_path)
    assert list(df.eval_id) == ["ACT-01", "RAG-01", "MEM-15"]
    assert df.loc[0, "auto_score"] == 1 and df.loc[0, "routing_ok"] == True  # noqa: E712
    assert df.loc[1, "routing_ok"] == False and df.loc[1, "needs_manual_review"]  # noqa: E712
    assert (tmp_path / "eval_results.csv").exists() and (tmp_path / "eval_summary.md").exists()
