import streamlit as st
from src.cloud_secrets import load_cloud_secrets as _load_cloud_secrets

_load_cloud_secrets()   # cloud keys must reach os.environ before auth/assistant import

from src.auth import login_user, register_user, issue_token, verify_token
from src.database import init_db, seed_demo_data
from src.ui import render_dashboard, render_products, render_suppliers, render_transactions, render_reports, render_assistant

st.set_page_config(page_title="Smart Inventory Pro", page_icon="📦", layout="wide", initial_sidebar_state="expanded")

# Global visual system: midnight navy, soft surfaces and violet accent.
st.markdown(r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
:root { --bg:#0b1020; --panel:#121a2d; --panel2:#172139; --line:rgba(148,163,184,.14); --muted:#98a6c3; --text:#eef2ff; --accent:#8b75ff; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background: radial-gradient(ellipse at 15% 0%, rgba(124,92,252,.13), transparent 34%), radial-gradient(ellipse at 95% 12%, rgba(43,174,190,.08), transparent 28%), var(--bg); color:var(--text); }
[data-testid="stHeader"] { background:rgba(11,16,32,.72); }
.main .block-container { max-width:1500px; padding-top:2.2rem; padding-bottom:3rem; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#111a2e 0%,#0e1628 100%); border-right:1px solid var(--line); }
[data-testid="stSidebar"] > div:first-child { padding-top:1.2rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#a8b5d0; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding:9px 12px; border-radius:10px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:rgba(139,117,255,.12); }
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-checked="true"] { background:rgba(139,117,255,.18); }
.page-heading { margin:0 0 1.6rem 0; padding:0 0 1.35rem 0; border-bottom:1px solid var(--line); }
.page-eyebrow { color:#a995ff; font-size:.72rem; font-weight:800; letter-spacing:.15em; margin-bottom:.55rem; }
.page-title { font-family:'Space Grotesk',sans-serif; font-size:2.05rem; line-height:1.15; font-weight:700; color:#f5f6ff; letter-spacing:-.04em; }
.page-subtitle { color:var(--muted); font-size:.94rem; margin-top:.45rem; }
.section-title { font-family:'Space Grotesk',sans-serif; font-size:1.13rem; font-weight:600; color:#eef2ff; margin:.35rem 0 .2rem; }
.metric-card { min-height:142px; padding:17px 18px; border-radius:17px; border:1px solid var(--line); background:linear-gradient(145deg,rgba(25,36,61,.96),rgba(17,26,45,.96)); box-shadow:0 12px 30px rgba(0,0,0,.12); }
.metric-top { display:flex; justify-content:space-between; align-items:center; color:#9eabc7; font-size:.68rem; letter-spacing:.09em; font-weight:800; }
.metric-icon { display:grid; place-items:center; width:32px; height:32px; border-radius:10px; background:rgba(139,117,255,.16); color:#b7aaff; font-size:1rem; }
.metric-value { font-family:'Space Grotesk',sans-serif; font-size:1.8rem; font-weight:700; color:#f5f6ff; margin-top:13px; letter-spacing:-.04em; }
.metric-hint { color:#8291af; font-size:.75rem; margin-top:2px; }
.watch-row { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:11px 2px 7px; }
.watch-name { font-weight:700; color:#edf1ff; font-size:.88rem; }
.watch-meta { color:#8593b1; font-size:.72rem; margin-top:2px; }
.watch-stock { white-space:nowrap; color:#f5bd68; font-size:.8rem; }
.watch-stock b { color:#ffe0a8; font-size:1rem; }
.stock-track { height:5px; border-radius:20px; background:#26324b; overflow:hidden; margin-bottom:7px; }
.stock-fill { height:100%; border-radius:20px; background:linear-gradient(90deg,#f2a85b,#f07878); }
.summary-card,.empty-state { padding:20px; border-radius:15px; border:1px solid var(--line); background:rgba(19,29,49,.78); color:#9eabc7; }
.empty-state { margin-top:10px; min-height:90px; display:flex; align-items:center; }
.success-state { color:#72d9b2; border-color:rgba(53,201,165,.22); }
.summary-line { display:flex; justify-content:space-between; gap:16px; padding:13px 2px; border-bottom:1px solid var(--line); color:#a8b5d0; }
.summary-line b { color:#f2f4ff; font-family:'Space Grotesk',sans-serif; }
.summary-foot { color:#8492ae; font-size:.76rem; padding-top:14px; }
.spacer-sm { height:1.25rem; }
[data-testid="stMetric"], [data-testid="stDataFrame"], [data-testid="stPlotlyChart"] { border-radius:14px; }
[data-testid="stDataFrame"] { border:1px solid var(--line); overflow:hidden; }
[data-testid="stExpander"] { border:1px solid var(--line); border-radius:14px; background:rgba(18,26,45,.62); }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap:8px; border-bottom:1px solid var(--line); }
[data-testid="stTabs"] button[role="tab"] { border-radius:10px 10px 0 0; padding:10px 16px; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] button { border-radius:10px; font-weight:700; min-height:42px; border:1px solid rgba(139,117,255,.35); }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] { background:linear-gradient(110deg,#765cf0,#947cff); color:white; border:0; }
.stTextInput input, .stNumberInput input, [data-baseweb="select"] > div { background:#111b30; border-color:rgba(148,163,184,.2); border-radius:10px; }
.stTextInput label, .stNumberInput label, .stSelectbox label, .stTextArea label { color:#c3cce0; font-weight:600; }
hr { border-color:var(--line); }
.auth-wrap { max-width:560px; margin:4vh auto 0; padding:34px; border-radius:22px; border:1px solid var(--line); background:linear-gradient(145deg,rgba(24,35,60,.96),rgba(15,23,40,.97)); box-shadow:0 24px 80px rgba(0,0,0,.32); }
.auth-brand { text-align:center; font-family:'Space Grotesk',sans-serif; font-size:2rem; font-weight:700; color:#f4f5ff; letter-spacing:-.04em; }
.auth-sub { text-align:center; color:#98a6c3; margin:.45rem 0 1.5rem; }
.brand-mark { display:inline-grid; place-items:center; width:42px; height:42px; margin-right:8px; border-radius:13px; background:linear-gradient(135deg,#765cf0,#a18cff); color:white; }
@media (max-width:700px) { .page-title{font-size:1.65rem}.metric-card{min-height:125px;padding:13px}.metric-value{font-size:1.45rem} }
/* Premium finishing layer */
.stApp { background-image: radial-gradient(circle at 8% 8%, rgba(139,117,255,.16), transparent 27%), radial-gradient(circle at 92% 22%, rgba(53,201,165,.09), transparent 24%), linear-gradient(135deg,#0a1020 0%,#0d1426 52%,#0a1020 100%); }
.main .block-container { max-width:1540px; padding-left:clamp(1rem,3vw,3rem); padding-right:clamp(1rem,3vw,3rem); }
.page-heading { position:relative; overflow:hidden; padding:1.15rem 1.35rem 1.35rem; border:1px solid rgba(148,163,184,.13); border-radius:20px; background:linear-gradient(110deg,rgba(27,37,64,.82),rgba(17,27,47,.45)); box-shadow:0 16px 42px rgba(0,0,0,.12); }
.page-heading:after { content:''; position:absolute; width:220px; height:220px; right:-75px; top:-135px; border-radius:50%; background:rgba(139,117,255,.14); filter:blur(2px); pointer-events:none; }
.page-title { font-size:2.2rem; }
.metric-card { position:relative; overflow:hidden; transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }
.metric-card:after { content:''; position:absolute; right:-28px; bottom:-52px; width:118px; height:118px; border-radius:50%; background:rgba(139,117,255,.08); }
.metric-card:hover { transform:translateY(-3px); border-color:rgba(139,117,255,.42); box-shadow:0 18px 36px rgba(0,0,0,.22); }
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"], [data-testid="stTable"] { border:1px solid rgba(148,163,184,.12); border-radius:16px; background:rgba(17,26,45,.45); padding:5px; }
[data-testid="stTabs"] button[role="tab"] { transition:all .18s ease; }
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background:rgba(139,117,255,.16); color:#d9d0ff; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color:#a995ff; color:#fff; box-shadow:0 7px 20px rgba(124,92,252,.16); }
[data-testid="stSidebar"] [data-testid="stRadio"] label { transition:background .16s ease,transform .16s ease; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { transform:translateX(3px); }
.stTextInput input:focus, .stNumberInput input:focus { border-color:#8b75ff; box-shadow:0 0 0 1px #8b75ff; }
</style>
""", unsafe_allow_html=True)

init_db()
seed_demo_data()

if "user" not in st.session_state:
    st.session_state.user = None
if "jwt" not in st.session_state:
    st.session_state.jwt = None


def logout():
    st.session_state.user = None
    st.session_state.jwt = None
    # Conversation history is per-user and must not survive a logout.
    st.session_state.chat_histories = {}
    st.rerun()


def auth_screen():
    st.markdown('''<div class="auth-wrap"><div class="auth-brand"><span class="brand-mark">▦</span>Smart Inventory Pro</div>
    <div class="auth-sub">Intelligent inventory management, beautifully organised.</div></div>''', unsafe_allow_html=True)
    left, center, right = st.columns([1, 1.5, 1])
    with center:
        tab1, tab2 = st.tabs(["Sign in", "Create account"])
        with tab1:
            username = st.text_input("Username", key="login_username", placeholder="Enter your username")
            password = st.text_input("Password", type="password", key="login_password", placeholder="Enter your password")
            if st.button("Sign in  →", type="primary", use_container_width=True):
                user = login_user(username, password)
                if user:
                    token = issue_token(user["id"], user["username"])
                    st.session_state.user, st.session_state.jwt = user, token
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
            st.caption("Demo access: admin / Admin123!")
        with tab2:
            new_user = st.text_input("Choose username", key="reg_username", placeholder="Create a username")
            new_pass = st.text_input("Choose password", type="password", key="reg_password", placeholder="At least 8 characters")
            confirm = st.text_input("Confirm password", type="password", key="reg_confirm", placeholder="Repeat your password")
            if st.button("Create account  →", use_container_width=True):
                if len(new_pass) < 8:
                    st.error("Password must contain at least 8 characters.")
                elif new_pass != confirm:
                    st.error("Passwords do not match.")
                else:
                    ok, message = register_user(new_user, new_pass)
                    (st.success if ok else st.error)(message)


if not st.session_state.user:
    auth_screen()
    st.stop()

claims = verify_token(st.session_state.jwt)
if not claims or claims.get("user_id") != st.session_state.user["id"]:
    st.session_state.user = None
    st.session_state.jwt = None
    st.error("Your session expired. Please sign in again.")
    st.stop()

user = st.session_state.user
with st.sidebar:
    st.markdown('''<div style="display:flex;align-items:center;gap:10px;margin:0 0 5px">
    <div style="display:grid;place-items:center;width:39px;height:39px;border-radius:12px;background:linear-gradient(135deg,#765cf0,#a18cff);color:white;font-size:20px">▦</div>
    <div style="font-family:'Space Grotesk',sans-serif;font-size:1.15rem;font-weight:700;color:#f4f5ff">Smart Inventory<br><span style="color:#a995ff">PRO</span></div></div>''', unsafe_allow_html=True)
    st.caption("YOUR INVENTORY WORKSPACE")
    st.markdown("---")
    st.markdown(f"**{user['username']}**  \n<small style='color:#8998b5'>Signed in · Local workspace</small>", unsafe_allow_html=True)
    page = st.radio("NAVIGATION", ["Overview", "Products", "Suppliers", "Purchases & Sales", "Reports", "AI Assistant"], label_visibility="collapsed",
                    format_func=lambda x: {"Overview":"◫   Overview", "Products":"▦   Products", "Suppliers":"♧   Suppliers", "Purchases & Sales":"⇄   Purchases & Sales", "Reports":"▤   Reports", "AI Assistant":"✦   AI Assistant"}[x])
    st.markdown("---")
    st.caption("LOCAL MODE  ·  SQLITE DATABASE")
    if st.button("↪  Log out", use_container_width=True):
        logout()

if page == "Overview":
    render_dashboard(user)
elif page == "Products":
    render_products(user)
elif page == "Suppliers":
    render_suppliers(user)
elif page == "Purchases & Sales":
    render_transactions(user)
elif page == "Reports":
    render_reports(user)
elif page == "AI Assistant":
    render_assistant(user)
