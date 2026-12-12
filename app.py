"""Streamlit chat app. Run with: streamlit run app.py"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from sqlbot.agent import SQLAgent, history_from_turns, make_client
from sqlbot.db import DEFAULT_DB, connect_readonly

EXAMPLES = [
    "How many work orders are in the open backlog, and how many are over a year old?",
    "What is the median days to close for pothole repairs in FY2026?",
    "Which 5 work types have the most completed-but-never-closed orders?",
    "What share of closed orders were closed within 7 days, by fiscal year?",
    "Which data-quality problem affects the most work orders?",
]

st.set_page_config(page_title="Ask the Work-Order Data", page_icon="🛠️")
st.title("Ask the Work-Order Data")
st.caption(
    "Plain-English questions about 583,011 DC DOT Cityworks work orders (FY2023-FY2027). "
    "Claude writes read-only SQL, runs it, and answers from the results."
)


@st.cache_resource
def get_agent() -> SQLAgent:
    return SQLAgent(make_client(), connect_readonly(DEFAULT_DB))


try:
    agent = get_agent()
except Exception as err:  # missing key or database: show setup help instead of a traceback
    st.error(f"Setup needed: {err}")
    st.stop()

if "turns" not in st.session_state:
    st.session_state.turns = []  # list of (question, AgentResult)

with st.sidebar:
    st.subheader("Try asking")
    for example in EXAMPLES:
        if st.button(example, use_container_width=True):
            st.session_state.pending = example
    if st.button("Clear chat"):
        st.session_state.turns = []


def show_result(result) -> None:
    st.markdown(result.answer)
    if result.queries:
        with st.expander(f"SQL and results ({len(result.queries)} quer{'y' if len(result.queries) == 1 else 'ies'})"):
            for q in result.queries:
                if q.purpose:
                    st.caption(q.purpose)
                st.code(q.sql, language="sql")
                if "error" in q.result:
                    st.warning(q.result["error"])
                else:
                    st.dataframe(pd.DataFrame(q.result["rows"], columns=q.result["columns"]),
                                 hide_index=True)
    st.caption(f"{result.steps} model calls · {result.input_tokens + result.output_tokens:,} tokens")


for question, result in st.session_state.turns:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        show_result(result)

question = st.chat_input("Ask a question about the work orders") or st.session_state.pop("pending", None)
if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Querying..."):
            history = history_from_turns([(q, r.answer) for q, r in st.session_state.turns[-4:]])
            result = agent.ask(question, history)
        show_result(result)
    st.session_state.turns.append((question, result))
