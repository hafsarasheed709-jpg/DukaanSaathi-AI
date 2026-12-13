"""AI Business Assistant - conversational help grounded in the shop's real numbers."""
import streamlit as st

import ai_engine
import business_logic as bl
import database as db
from components import ui

ui.setup_page()
ui.page_header("AI Business Assistant", "Ask anything about your sales, stock, expenses and customers.", "💬")

QUICK = [
    "How can I increase my sales?",
    "How should I manage my inventory?",
    "Which products should I promote?",
    "How can I reduce business expenses?",
    "What are my business weaknesses?",
]

if "chat" not in st.session_state:
    st.session_state.chat = []

sales, expenses, products, customers = bl.load_all(db)
facts = bl.build_facts(sales, expenses, products, customers)
facts_text = bl.facts_to_text(facts)

st.caption("Suggested questions")
cols = st.columns(3)
for i, q in enumerate(QUICK):
    if cols[i % 3].button(q, key=f"quick_{i}", use_container_width=True):
        st.session_state.pending_question = q

top = st.columns([6, 1])
if top[1].button("Clear chat"):
    st.session_state.chat = []
    st.rerun()

typed = st.chat_input("Type your business question...")
question = typed or st.session_state.pop("pending_question", None)


def show(msg):
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            ui.ai_label(msg["result"])
        st.markdown(msg["content"])


if not st.session_state.chat and not question:
    ui.empty_state("No messages yet. Pick a suggested question or type your own below.")

for m in st.session_state.chat:
    show(m)

if question:
    user_msg = {"role": "user", "content": question}
    st.session_state.chat.append(user_msg)
    show(user_msg)
    with st.chat_message("assistant"):
        with st.spinner("Analysing your business data..."):
            prompt = ai_engine.assistant_prompt(question, facts_text, st.session_state.chat[:-1])
            result = ai_engine.generate(prompt, lambda: ai_engine.demo_assistant(question, facts), system=ai_engine.ASSISTANT_SYSTEM)
        ui.ai_label(result)
        st.markdown(result.text)
    st.session_state.chat.append({"role": "assistant", "content": result.text, "result": result})
