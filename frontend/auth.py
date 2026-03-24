"""Simple password authentication for the Streamlit dashboard."""

import os
import streamlit as st


def check_password() -> bool:
    """Display a password input and validate against the configured password.

    Returns True if authenticated, False otherwise.
    """
    if st.session_state.get("authenticated"):
        return True

    password = os.environ.get("APP_PASSWORD", "demo123")

    st.title("FMCG Discount Orchestrator")
    st.markdown("Please enter the password to access the dashboard.")

    entered = st.text_input("Password", type="password", key="password_input")
    if st.button("Login"):
        if entered == password:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password. Please try again.")

    return False
