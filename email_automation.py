#!/usr/bin/env python3
"""
Professional Email Automation App
Features: Beautiful UI, Multiple recipients, File attachments, 
HTML templates, Dark mode, Analytics, Scheduler
"""

import base64
import os
import json
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

import pandas as pd
import streamlit as st
from apscheduler.schedulers.background import BackgroundScheduler
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
LOG_FILE = "email_log.csv"

# ─── Page Config ───────────────────────────────────────────────
st.set_page_config(
    page_title="MailFlow Pro",
    page_icon="✉️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Custom CSS ────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:wght@300;400;500&display=swap');

:root {
    --bg: #0a0a0f;
    --surface: #13131a;
    --surface2: #1c1c28;
    --accent: #6c63ff;
    --accent2: #ff6584;
    --text: #e8e8f0;
    --muted: #6b6b8a;
    --border: #2a2a3d;
    --success: #00d4aa;
    --warning: #ffb347;
}

* { font-family: 'DM Sans', sans-serif; }

.stApp {
    background: var(--bg);
    color: var(--text);
}

h1, h2, h3 { font-family: 'Syne', sans-serif !important; }

.main-header {
    background: linear-gradient(135deg, #6c63ff15, #ff658415);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 2rem;
    margin-bottom: 2rem;
    position: relative;
    overflow: hidden;
}

.main-header::before {
    content: '';
    position: absolute;
    top: -50%;
    right: -20%;
    width: 400px;
    height: 400px;
    background: radial-gradient(circle, #6c63ff20, transparent 70%);
    pointer-events: none;
}

.stat-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 1.5rem;
    text-align: center;
    transition: all 0.3s ease;
}

.stat-number {
    font-family: 'Syne', sans-serif;
    font-size: 2.5rem;
    font-weight: 800;
    background: linear-gradient(135deg, #6c63ff, #ff6584);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.stat-label {
    color: var(--muted);
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}

.section-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1rem;
}

.template-card {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1rem;
    cursor: pointer;
    transition: all 0.2s ease;
    margin-bottom: 0.5rem;
}

.template-card:hover {
    border-color: var(--accent);
    transform: translateY(-2px);
}

.log-success { color: #00d4aa; }
.log-error { color: #ff6584; }
.log-scheduled { color: #ffb347; }

.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    background: var(--surface2) !important;
    border: 1px solid var(--border) !important;
    color: var(--text) !important;
    border-radius: 10px !important;
}

.stButton > button {
    background: linear-gradient(135deg, #6c63ff, #8b5cf6) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.6rem 2rem !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: 0.05em !important;
    transition: all 0.3s ease !important;
}

.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 25px #6c63ff40 !important;
}

.sidebar .stButton > button {
    background: var(--surface2) !important;
    width: 100% !important;
}

[data-testid="stSidebar"] {
    background: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
}

.stDataFrame { border-radius: 12px; overflow: hidden; }

div[data-testid="stMetricValue"] {
    font-family: 'Syne', sans-serif !important;
    font-size: 2rem !important;
    color: var(--accent) !important;
}
</style>
""", unsafe_allow_html=True)


# ─── Auth ──────────────────────────────────────────────────────
def authenticate():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except GoogleAuthError as e:
                st.error(f"Token refresh failed: {e}")
                st.stop()
        else:
            if not os.path.exists("credentials.json"):
                st.error("❌ credentials.json not found!")
                st.stop()
            try:
                flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
                creds = flow.run_local_server(port=0)
            except Exception as e:
                st.error(f"❌ Auth failed: {e}")
                st.stop()
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    try:
        return build("gmail", "v1", credentials=creds)
    except Exception as e:
        st.error(f"❌ Gmail service failed: {e}")
        st.stop()


def create_message(sender, recipients, subject, body, html=False, attachments=None):
    msg = MIMEMultipart("mixed")
    msg["From"] = sender
    msg["To"] = ", ".join(recipients) if isinstance(recipients, list) else recipients
    msg["Subject"] = subject

    if html:
        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(body, "plain"))
        alt.attach(MIMEText(body, "html"))
        msg.attach(alt)
    else:
        msg.attach(MIMEText(body, "plain"))

    if attachments:
        for att in attachments:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(att["data"])
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f'attachment; filename="{att["name"]}"')
            msg.attach(part)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return {"raw": raw}


def send_email(service, message):
    try:
        sent = service.users().messages().send(userId="me", body=message).execute()
        return {"status": "success", "id": sent.get("id")}
    except HttpError as e:
        err = e.error_details[0]["message"] if e.error_details else str(e)
        return {"status": "error", "error": err}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def log_result(to, subject, status, details=""):
    entry = {
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "to": to if isinstance(to, str) else ", ".join(to),
        "subject": subject,
        "status": status,
        "details": details,
    }
    df = pd.DataFrame([entry])
    if os.path.isfile(LOG_FILE):
        df.to_csv(LOG_FILE, mode="a", header=False, index=False)
    else:
        df.to_csv(LOG_FILE, mode="w", header=True, index=False)


def get_log():
    if os.path.isfile(LOG_FILE):
        return pd.read_csv(LOG_FILE)
    return pd.DataFrame(columns=["timestamp", "to", "subject", "status", "details"])


# ─── Templates ─────────────────────────────────────────────────
TEMPLATES = {
    "📢 Newsletter": {
        "subject": "Our Latest Newsletter 🎉",
        "body": "<h2>Hello!</h2><p>Here are our latest updates...</p><p>Best regards</p>"
    },
    "🤝 Follow Up": {
        "subject": "Following Up - {topic}",
        "body": "<p>Hi,</p><p>I wanted to follow up on our previous conversation...</p><p>Looking forward to your response!</p>"
    },
    "🎉 Invitation": {
        "subject": "You're Invited! 🎊",
        "body": "<h2>You're Invited!</h2><p>We would love to have you join us for...</p>"
    },
    "⚠️ Reminder": {
        "subject": "Reminder: {topic}",
        "body": "<p>Hi,</p><p>This is a friendly reminder about...</p>"
    },
}

# ─── Sidebar ───────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style='text-align:center; padding: 1rem 0;'>
        <div style='font-family: Syne, sans-serif; font-size: 1.5rem; font-weight: 800; 
                    background: linear-gradient(135deg, #6c63ff, #ff6584); 
                    -webkit-background-clip: text; -webkit-text-fill-color: transparent;'>
            ✉️ MailFlow Pro
        </div>
        <div style='color: #6b6b8a; font-size: 0.8rem;'>Professional Email Automation</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    page = st.radio("Navigation", ["✉️ Compose", "📊 Analytics", "⚙️ Settings"], label_visibility="collapsed")
    st.markdown("---")

    log_df = get_log()
    total = len(log_df)
    success = len(log_df[log_df["status"] == "success"]) if total > 0 else 0
    scheduled = len(log_df[log_df["status"] == "scheduled"]) if total > 0 else 0

    st.markdown(f"""
    <div style='padding: 0.5rem;'>
        <div style='color: #6b6b8a; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 0.5rem;'>Quick Stats</div>
        <div style='display: flex; justify-content: space-between; margin-bottom: 0.3rem;'>
            <span style='color: #e8e8f0;'>Total Sent</span>
            <span style='color: #6c63ff; font-weight: 700;'>{total}</span>
        </div>
        <div style='display: flex; justify-content: space-between; margin-bottom: 0.3rem;'>
            <span style='color: #e8e8f0;'>Successful</span>
            <span style='color: #00d4aa; font-weight: 700;'>{success}</span>
        </div>
        <div style='display: flex; justify-content: space-between;'>
            <span style='color: #e8e8f0;'>Scheduled</span>
            <span style='color: #ffb347; font-weight: 700;'>{scheduled}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ─── Session State ─────────────────────────────────────────────
if "scheduler" not in st.session_state:
    st.session_state.scheduler = BackgroundScheduler()
    st.session_state.scheduler.start()

if "selected_template" not in st.session_state:
    st.session_state.selected_template = None

# ─── Compose Page ──────────────────────────────────────────────
if "Compose" in page:
    st.markdown("""
    <div class='main-header'>
        <h1 style='font-family: Syne, sans-serif; font-size: 2.2rem; margin: 0; font-weight: 800;'>
            Compose Email ✉️
        </h1>
        <p style='color: #6b6b8a; margin: 0.5rem 0 0;'>Send beautiful emails instantly or schedule them for later</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        st.markdown("#### 📬 Recipients")

        sender = st.text_input("From", placeholder="your@gmail.com", key="sender")
        to_input = st.text_input("To (comma separate multiple)", placeholder="friend@example.com, team@company.com")
        recipients = [r.strip() for r in to_input.split(",") if r.strip()]

        if recipients:
            st.markdown(f"<div style='color: #00d4aa; font-size: 0.85rem;'>✓ {len(recipients)} recipient(s)</div>", unsafe_allow_html=True)

        subject = st.text_input("Subject", placeholder="Your email subject...")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        st.markdown("#### 📝 Message")
        use_html = st.toggle("HTML Mode", value=False)
        body = st.text_area("", placeholder="Write your message here...", height=200, label_visibility="collapsed")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        st.markdown("#### 📎 Attachments")
        uploaded_files = st.file_uploader("Attach files", accept_multiple_files=True, label_visibility="collapsed")
        if uploaded_files:
            st.markdown(f"<div style='color: #6c63ff;'>📎 {len(uploaded_files)} file(s) attached</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        st.markdown("#### ⏰ Schedule")
        schedule_later = st.checkbox("Schedule for later?")
        scheduled_dt = None
        if schedule_later:
            c1, c2 = st.columns(2)
            with c1:
                s_date = st.date_input("Date", min_value=datetime.now().date())
            with c2:
                s_time = st.time_input("Time")
            scheduled_dt = datetime.combine(s_date, s_time)
            st.markdown(f"<div style='color: #ffb347;'>⏰ Scheduled: {scheduled_dt.strftime('%b %d, %Y at %I:%M %p')}</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        send_btn = st.button("🚀 Send Email" if not schedule_later else "⏰ Schedule Email", use_container_width=True)

        if send_btn:
            if not all([sender, recipients, subject, body]):
                st.error("❗ Please fill all required fields!")
            else:
                service = authenticate()
                attachments = []
                if uploaded_files:
                    for f in uploaded_files:
                        attachments.append({"name": f.name, "data": f.read()})

                msg = create_message(sender, recipients, subject, body, use_html, attachments if attachments else None)

                if not schedule_later:
                    with st.spinner("Sending..."):
                        result = send_email(service, msg)
                    if result["status"] == "success":
                        st.success(f"✅ Email sent to {len(recipients)} recipient(s)!")
                        st.balloons()
                        log_result(recipients, subject, "success", f"ID: {result['id']}")
                    else:
                        st.error(f"❌ Failed: {result['error']}")
                        log_result(recipients, subject, "error", result["error"])
                else:
                    utc_dt = scheduled_dt.astimezone(timezone.utc)
                    def job():
                        r = send_email(service, msg)
                        log_result(recipients, subject, r["status"], r.get("id", r.get("error", "")))
                    st.session_state.scheduler.add_job(job, trigger="date", run_date=utc_dt)
                    st.success(f"⏰ Email scheduled for {scheduled_dt.strftime('%b %d, %Y at %I:%M %p')}!")
                    log_result(recipients, subject, "scheduled", f"Run at: {utc_dt.isoformat()}")

    with col2:
        st.markdown("#### 📋 Templates")
        for name, tmpl in TEMPLATES.items():
            if st.button(name, key=f"tmpl_{name}", use_container_width=True):
                st.session_state.selected_template = tmpl
                st.info(f"Template loaded! Copy subject: **{tmpl['subject']}**")

        if st.session_state.selected_template:
            st.markdown("---")
            st.markdown("**Template Preview:**")
            t = st.session_state.selected_template
            st.code(t["subject"], language=None)
            st.code(t["body"][:100] + "...", language="html")

        st.markdown("---")
        st.markdown("#### 💡 Tips")
        st.info("Use commas to add multiple recipients!")
        st.info("Toggle HTML mode for rich formatting!")

# ─── Analytics Page ────────────────────────────────────────────
elif "Analytics" in page:
    st.markdown("""
    <div class='main-header'>
        <h1 style='font-family: Syne, sans-serif; font-size: 2.2rem; margin: 0; font-weight: 800;'>
            Analytics 📊
        </h1>
        <p style='color: #6b6b8a; margin: 0.5rem 0 0;'>Track your email performance</p>
    </div>
    """, unsafe_allow_html=True)

    log_df = get_log()

    if len(log_df) == 0:
        st.info("📭 No emails sent yet. Start sending to see analytics!")
    else:
        total = len(log_df)
        success = len(log_df[log_df["status"] == "success"])
        errors = len(log_df[log_df["status"] == "error"])
        scheduled = len(log_df[log_df["status"] == "scheduled"])

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Total Emails", total)
        with c2:
            st.metric("✅ Successful", success)
        with c3:
            st.metric("❌ Errors", errors)
        with c4:
            st.metric("⏰ Scheduled", scheduled)

        st.markdown("---")
        st.markdown("#### 📋 Email History")
        st.dataframe(log_df, use_container_width=True)

        csv = log_df.to_csv(index=False)
        st.download_button("⬇️ Download Log", csv, "email_log.csv", "text/csv")

# ─── Settings Page ─────────────────────────────────────────────
elif "Settings" in page:
    st.markdown("""
    <div class='main-header'>
        <h1 style='font-family: Syne, sans-serif; font-size: 2.2rem; margin: 0; font-weight: 800;'>
            Settings ⚙️
        </h1>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### 🔐 Authentication Status")
    if os.path.exists("token.json"):
        st.success("✅ Gmail authenticated!")
    else:
        st.warning("⚠️ Not authenticated yet. Send an email to authenticate.")

    if os.path.exists("credentials.json"):
        size = os.path.getsize("credentials.json")
        if size > 0:
            st.success("✅ credentials.json found!")
        else:
            st.error("❌ credentials.json is empty!")
    else:
        st.error("❌ credentials.json not found!")

    st.markdown("---")
    st.markdown("#### 🗑️ Clear Log")
    if st.button("Clear Email Log"):
        if os.path.exists(LOG_FILE):
            os.remove(LOG_FILE)
            st.success("Log cleared!")

    if os.path.exists("token.json"):
        if st.button("🔄 Re-authenticate"):
            os.remove("token.json")
            st.success("Token removed. Restart app to re-authenticate.")
