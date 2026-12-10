# Streamlit chat UI:  streamlit run visa_assistant/m4_response/ui.py

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import streamlit as st

# streamlit doesn't add the project root to the path, so imports would fail without this
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from visa_assistant.factory import build_assistant  # noqa: E402
from visa_assistant.m1_nlu.normalizer import doc_label  # noqa: E402


# build once, reuse on every rerun
@st.cache_resource
def get_assistant():
    return build_assistant()


# sidebar: live state + a "Start over" button
def render_sidebar(assistant) -> None:
    with st.sidebar:
        st.header("Conversation state")
        state = assistant.store.load(st.session_state.sid)
        if state:
            for slot, value in state.slots().items():
                st.write(f"**{slot}**: {value or '-'}")
            st.write("**documents you have**:")
            for doc_id in state.docs_held:
                st.write(f"- {doc_label(doc_id)}")
            st.write(f"**step**: {state.step}")
            if state.saved_checklist_id:
                st.success(f"Saved: {state.saved_checklist_id}")
        st.caption("NLU: " + (assistant.llm.name if assistant.llm else "offline rule-based"))
        if st.button("Start over"):
            assistant.reset(st.session_state.sid)
            st.session_state.clear()
            st.rerun()


assistant = get_assistant()
st.set_page_config(page_title="Visa Document Checklist", page_icon="🛂", layout="wide")
if "sid" not in st.session_state:
    st.session_state.sid = f"web-{uuid.uuid4().hex[:6]}"
    st.session_state.msgs = [("assistant", assistant.handle(st.session_state.sid, "hello").reply)]

render_sidebar(assistant)
st.title("Visa Document Checklist Assistant")
st.caption("Sample (synthetic) visa rules - not real visa advice.")
for role, text in st.session_state.msgs:
    with st.chat_message(role):
        if "[RULE-" in text or "Reference ID" in text:
            st.text(text)  # st.text keeps the checklist layout
        else:
            st.write(text)

if prompt := st.chat_input("e.g. I'm Indian and want to visit Germany for tourism"):
    reply = assistant.handle(st.session_state.sid, prompt).reply
    st.session_state.msgs += [("user", prompt), ("assistant", reply)]
    st.rerun()
