import streamlit as st
import google.generativeai as genai
import speech_recognition as sr
import json
import io
import os
import smtplib
import calendar
from email.mime.text import MIMEText
from datetime import date, datetime

# ─────────────────────────────────────────────
#  CONFIG & DIRECTORY SETUP
# ─────────────────────────────────────────────
st.set_page_config(page_title="AI Team Lead Pro", page_icon="🏢", layout="wide")

TASK_DIR = "employee_tasks"
if not os.path.exists(TASK_DIR):
    os.makedirs(TASK_DIR)

# ─────────────────────────────────────────────
#  SESSION STATE
# ─────────────────────────────────────────────
if "tasks" not in st.session_state:
    st.session_state.tasks = []
if "voice_text" not in st.session_state:
    st.session_state.voice_text = ""

# ─────────────────────────────────────────────
#  HELPER FUNCTIONS
# ─────────────────────────────────────────────

def send_task_email(to_email, emp_name, task_data, sender_mail, sender_pass):
    """Sends assignment email via Gmail SMTP"""
    subject = f"🚀 New Task Assigned: {task_data['category']}"
    body = f"Hello {emp_name},\n\nYou have a new assignment:\n\n" \
           f"Task: {task_data['task']}\nPriority: {task_data['priority'].upper()}\n" \
           f"Deadline: {task_data['deadline']}\n\nGood luck!"
    
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = sender_mail
    msg['To'] = to_email

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(sender_mail, sender_pass)
            server.sendmail(sender_mail, to_email, msg.as_string())
        return True
    except:
        return False

def save_task_to_file(emp_name, task_data):
    """Appends task to a local file for the specific employee"""
    file_path = os.path.join(TASK_DIR, f"{emp_name.lower()}_tasks.txt")
    with open(file_path, "a") as f:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        f.write(f"[{timestamp}] Category: {task_data['category']} | Task: {task_data['task']} | Priority: {task_data['priority']} | Deadline: {task_data['deadline']}\n")

def extract_tasks_with_gemini(api_key, text, employees):
    """Extracts structured JSON from voice text using Gemini Flash"""
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name="gemini-3.1-flash-lite-preview",
            generation_config={"temperature": 0.1, "response_mime_type": "application/json"}
        )
        prompt = f"""Extract tasks from: "{text}". Team: {list(employees.keys())}. 
        Format JSON: {{"tasks": [{{"employee": "Name", "task": "Desc", "priority": "high/medium", "deadline": "time", "category": "Dept"}}]}}"""
        response = model.generate_content(prompt)
        return json.loads(response.text).get("tasks", [])
    except Exception as e:
        st.error(f"AI Error: {e}")
        return []

# ─────────────────────────────────────────────
#  SIDEBAR: CONFIGURATION
# ─────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ System Config")
    api_key = st.text_input("Gemini API Key", type="password")
    
    st.divider()
    st.subheader("📧 Email Settings (Gmail)")
    sender_mail = st.text_input("Manager Email")
    sender_pass = st.text_input("App Password", type="password")
    
    st.divider()
    st.subheader("👥 Employee Directory")
    # Dynamic dictionary to store Name: Email
    if 'emp_dict' not in st.session_state:
        st.session_state.emp_dict = {"Alice": "alice@email.com", "Bob": "bob@email.com"}
    
    new_name = st.text_input("Add Name")
    new_mail = st.text_input("Add Email")
    if st.button("➕ Add Employee"):
        if new_name and new_mail:
            st.session_state.emp_dict[new_name] = new_mail
            st.success(f"Added {new_name}")

    st.divider()
    page = st.radio("Navigation", ["🎙️ Input", "📋 Review & Dispatch", "📊 Dashboard", "📅 Calendar"])

# ─────────────────────────────────────────────
#  PAGE 1: VOICE INPUT
# ─────────────────────────────────────────────
if page == "🎙️ Input":
    st.header("🎙️ Voice Task Input")
    if not api_key: st.warning("Enter API Key in Sidebar")
    
    audio_val = st.audio_input("Speak task instructions")
    
    if audio_val and api_key:
        if st.button("Process Voice Note", type="primary"):
            r = sr.Recognizer()
            with sr.AudioFile(io.BytesIO(audio_val.read())) as source:
                audio_data = r.record(source)
                text = r.recognize_google(audio_data)
                st.session_state.voice_text = text
            
            tasks = extract_tasks_with_gemini(api_key, text, st.session_state.emp_dict)
            st.session_state.tasks = tasks
            st.success(f"Extracted {len(tasks)} tasks! Go to Review page.")

# ─────────────────────────────────────────────
#  PAGE 2: REVIEW & DISPATCH (EMAIL + FILE)
# ─────────────────────────────────────────────
elif page == "📋 Review & Dispatch":
    st.header("📋 Final Review")
    if not st.session_state.tasks:
        st.info("No tasks extracted yet.")
    else:
        for i, t in enumerate(st.session_state.tasks):
            with st.container(border=True):
                col1, col2 = st.columns([3, 1])
                col1.write(f"**{t['employee']}**: {t['task']}")
                col2.caption(f"Category: {t['category']}")
        
        if st.button("🚀 Dispatch All (Email + Save Files)", type="primary"):
            if not sender_mail or not sender_pass:
                st.error("Missing Email credentials in sidebar!")
            else:
                progress = st.progress(0)
                for idx, t in enumerate(st.session_state.tasks):
                    emp_name = t['employee']
                    emp_email = st.session_state.emp_dict.get(emp_name)
                    
                    if emp_email:
                        # 1. Send Email
                        send_task_email(emp_email, emp_name, t, sender_mail, sender_pass)
                        # 2. Save to File
                        save_task_to_file(emp_name, t)
                    progress.progress((idx + 1) / len(st.session_state.tasks))
                st.success("All tasks dispatched and saved to employee folders!")

# ─────────────────────────────────────────────
#  PAGE 3: DASHBOARD (FILE VIEWER)
# ─────────────────────────────────────────────
elif page == "📊 Dashboard":
    st.header("📊 Employee Task History")
    selected_emp = st.selectbox("Select Employee to view file", list(st.session_state.emp_dict.keys()))
    
    file_path = os.path.join(TASK_DIR, f"{selected_emp.lower()}_tasks.txt")
    if os.path.exists(file_path):
        with open(file_path, "r") as f:
            st.text_area(f"Tasks for {selected_emp}", f.read(), height=300)
    else:
        st.info("No tasks recorded for this employee yet.")

# ─────────────────────────────────────────────
#  PAGE 4: CALENDAR VIEW
# ─────────────────────────────────────────────
elif page == "📅 Calendar":
    st.header("📅 Weekly Schedule")
    today = date.today()
    cal = calendar.monthcalendar(today.year, today.month)
    
    cols = st.columns(7)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for i, d in enumerate(days): cols[i].write(f"**{d}**")
    
    for week in cal:
        cols = st.columns(7)
        for i, day in enumerate(week):
            if day == 0:
                cols[i].write("")
            else:
                box = f"<div style='border:1px solid #ddd; height:80px; padding:5px; border-radius:5px;'>"
                box += f"<b>{day}</b>"
                if day == today.day:
                    for t in st.session_state.tasks:
                        box += f"<div style='font-size:10px; background:#e1f5fe; margin-top:2px;'>{t['employee']}</div>"
                box += "</div>"
                cols[i].markdown(box, unsafe_allow_html=True)