"""Uji manual agent di terminal:  python "Paket D/c8_chat_cli.py" --user U01
Perlu LLM_MODEL dan kunci API di .env, serta indeks Paket B (c4_rag_pipeline.py, c5_memory.py) sudah dibangun."""
import c8_config  # noqa: F401

import argparse

from c8_agent import PaceMateAgent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True, help="user_id, mis. U01")
    ap.add_argument("--session", default=None, help="id sesi (kosong = sesi baru)")
    args = ap.parse_args()

    agent = PaceMateAgent()
    sid = args.session or agent.new_session_id()
    print(f"PaceMate untuk {args.user} (sesi {sid}). Ketik 'keluar' untuk berhenti.")
    while True:
        q = input("\nKamu: ").strip()
        if q.lower() in ("keluar", "exit", "quit"):
            break
        if not q:
            continue
        r = agent.chat(args.user, q, sid)
        print(f"\nPaceMate: {r['reply']}")
        print(f"[tool: {r['tools_used'] or '-'} | ingatan: {r['memories_used'] or '-'}]")


if __name__ == "__main__":
    main()
