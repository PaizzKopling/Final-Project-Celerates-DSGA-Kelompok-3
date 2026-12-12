"""C8 - Agent PaceMate (LangGraph): LLM + dua tool + RAG + memori jangka panjang.

Alur satu giliran percakapan:

  load_context -> agent <-> tools -> save_memory -> END
      |             |                    |
      |             |                    +-- simpan percakapan sesi ke vector DB (C5)
      |             +-- LLM memutuskan sendiri memanggil tool 1, tool 2, keduanya, atau tidak sama sekali
      +-- ambil profil (get_profile) dan ingatan lama relevan (recall_memory), cek keluhan kesehatan
"""
import c8_config  # noqa: F401  (harus pertama)

import uuid
from datetime import date
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from c8_config import MAX_STEPS, MEMORY_TOP_K, get_llm
from c8_prompts import build_system_prompt, has_health_concern
from c8_tools import ALL_TOOLS

from c5_memory import get_profile, recall_memory, save_conversation


class AgentState(MessagesState):
    user_id: str
    conv_id: str
    profile: Optional[dict]
    memories: list
    health_flag: bool


def _text(content):
    """Isi pesan bisa berupa string atau daftar blok (tergantung penyedia LLM)."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)


def build_graph(llm=None, checkpointer=None):
    llm = llm or get_llm()
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    def load_context(state):
        last_user = next((m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
        question = _text(last_user.content) if last_user else ""
        user_id = state["user_id"]
        memories = [m for m in recall_memory(user_id, question, k=MEMORY_TOP_K)
                    if m["conv_id"] != state["conv_id"]]   # sesi ini sudah ada di riwayat pesan
        return {"profile": get_profile(user_id), "memories": memories,
                "health_flag": has_health_concern(question)}

    def agent(state):
        system = SystemMessage(build_system_prompt(
            state.get("profile"), state.get("memories"), state.get("health_flag")))
        return {"messages": [llm_with_tools.invoke([system] + state["messages"])]}

    def save_memory(state):
        # hanya teks pengguna dan asisten; hasil tool tidak disimpan
        turns = []
        for m in state["messages"]:
            if isinstance(m, HumanMessage):
                turns.append(("user", _text(m.content)))
            elif isinstance(m, AIMessage) and not m.tool_calls and _text(m.content).strip():
                turns.append(("assistant", _text(m.content)))
        save_conversation(state["user_id"], state["conv_id"], date.today().isoformat(), turns)
        return {}

    g = StateGraph(AgentState)
    g.add_node("load_context", load_context)
    g.add_node("agent", agent)
    g.add_node("tools", ToolNode(ALL_TOOLS))
    g.add_node("save_memory", save_memory)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "agent")
    g.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "save_memory"})
    g.add_edge("tools", "agent")
    g.add_edge("save_memory", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


class PaceMateAgent:
    """Antarmuka sederhana untuk Streamlit (Paket E) dan pengujian."""

    def __init__(self, llm=None):
        self.graph = build_graph(llm)

    @staticmethod
    def new_session_id():
        return uuid.uuid4().hex[:8]

    def chat(self, user_id, message, session_id):
        """Kirim satu pesan. Mengembalikan dict: reply, tools_used, memories_used, health_flag.

        conv_id dibentuk dari user_id + session_id supaya unik antar pengguna
        (save_conversation di Paket B menimpa percakapan yang conv_id-nya sama).
        """
        conv_id = f"{user_id}_{session_id}"
        out = self.graph.invoke(
            {"messages": [HumanMessage(message)], "user_id": user_id, "conv_id": conv_id},
            config={"configurable": {"thread_id": conv_id, "user_id": user_id},
                    "recursion_limit": 2 * MAX_STEPS + 4})
        msgs = out["messages"]
        last_h = max(i for i, m in enumerate(msgs) if isinstance(m, HumanMessage))
        turn = msgs[last_h + 1:]
        tools_used = [c["name"] for m in turn if isinstance(m, AIMessage) for c in m.tool_calls]
        return {"reply": _text(msgs[-1].content), "tools_used": tools_used,
                "memories_used": [m["conv_id"] for m in out["memories"]],
                "health_flag": out["health_flag"]}
