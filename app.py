import pandas as pd, plotly.express as px, streamlit as st
from datetime import datetime
import threading
import time
import db, agent, jobs

st.set_page_config(page_title="Laptop Store Sales Agent", page_icon="💻", layout="wide")

@st.cache_resource
def boot():
    db.init()
    def run_jobs():
        next_followups = time.monotonic() + 60
        daily_run = None
        while True:
            now = datetime.now()
            if time.monotonic() >= next_followups:
                jobs.followups()
                next_followups = time.monotonic() + 60
            if now.hour == 20 and now.minute == 0 and daily_run != now.date():
                jobs.daily()
                daily_run = now.date()
            time.sleep(1)

    worker = threading.Thread(target=run_jobs, daemon=True)
    worker.start()
    return worker

boot()
page = st.sidebar.radio("View", ["Chat", "Manager dashboard"])

if page == "Chat":
    lid = st.sidebar.text_input("Customer ID (synthetic)", "customer-001").strip() or "customer-001"
    st.title("Find your laptop")
    st.caption("AI sales assistant. Demo store: no real payments.")
    st.dataframe(pd.DataFrame(db.q("SELECT name,price,specs,stock FROM products")), hide_index=True)
    for m in db.q("SELECT role,text FROM messages WHERE lead=? ORDER BY id", (lid,)):
        st.chat_message(m["role"]).write(m["text"])
    if text := st.chat_input("Tell me what you need"):
        agent.chat(lid, text)
        st.rerun()
else:
    st.title("Sales performance")
    if st.sidebar.text_input("Manager password", type="password") != st.secrets.get("ADMIN_PASSWORD", "demo"):
        st.info("Enter the manager password in the sidebar.")
        st.stop()
    if st.button("Run follow-ups now (demo)"):
        st.success(f"{jobs.followups(force=True)} follow-ups sent")
    leads = pd.DataFrame(db.q("SELECT * FROM leads"))
    if leads.empty:
        st.info("No leads yet. Start a chat first.")
        st.stop()
    a, b, c = st.columns(3)
    a.metric("Leads", len(leads))
    b.metric("Converted", int((leads.status == "Converted").sum()))
    c.metric("Pending follow-ups", int(leads.follow_at.notna().sum()))
    st.plotly_chart(px.bar(leads.status.value_counts(), title="Lead status"))
    st.dataframe(leads, hide_index=True)
    text = jobs.report()
    st.markdown(text)
    st.download_button("Download report", text, "report.md")
