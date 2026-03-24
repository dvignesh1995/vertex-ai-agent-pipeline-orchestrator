"""Streamlit chatbot dashboard for the FMCG Discount Orchestrator."""

import streamlit as st
from auth import check_password
from chat_client import AgentClient

st.set_page_config(
    page_title="FMCG Discount Orchestrator",
    page_icon="📊",
    layout="centered",
)

# --- Authentication Gate ---
if not check_password():
    st.stop()

# --- Initialize Client and Session ---
client = AgentClient()

# Check backend health
if not client.health_check():
    st.error("Cannot connect to the backend service. Please ensure it is running.")
    st.info("Start the backend with: `python -m uvicorn backend.main:app --port 8000`")
    st.stop()

# Create or reuse session
if "session_id" not in st.session_state:
    try:
        st.session_state.session_id = client.create_session()
    except Exception as e:
        st.error(f"Failed to create session: {e}")
        st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "initialized" not in st.session_state:
    st.session_state.initialized = False

# --- Chat UI ---
st.title("FMCG Discount Orchestrator")
st.caption("Chat with the AI agent to configure and run discount pipelines.")

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# On first load, send an initial message to trigger the agent's greeting
if not st.session_state.initialized:
    st.session_state.initialized = True
    with st.chat_message("assistant"):
        with st.spinner("Loading agent..."):
            try:
                response = client.send_message(
                    session_id=st.session_state.session_id,
                    user_id="default_user",
                    message="Hello",
                )
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                st.error(f"Error communicating with agent: {e}")

# Handle user input
if user_input := st.chat_input("Type your message..."):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Get agent response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                response = client.send_message(
                    session_id=st.session_state.session_id,
                    user_id="default_user",
                    message=user_input,
                )
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                error_msg = f"Error: {e}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
