import streamlit as st
import pandas as pd
import os
import io
import time
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Production Planner Dashboard",
    layout="wide"
)

st.markdown("""
<style>
    .block-container { padding-top: 1rem; padding-bottom: 0rem; }
    div[data-testid="stVerticalBlock"] > div { margin-bottom: 0rem; }
    div[data-testid="metric-container"] { padding: 0.4rem 0.6rem; }
    hr { margin: 0.3rem 0 !important; }
    div[data-testid="stAlert"] { padding: 0.5rem 0.75rem; }
    div[data-testid="stSelectbox"] { margin-bottom: 0rem; }
</style>
""", unsafe_allow_html=True)

# =====================================
# LOAD & PROCESS EXCEL DATA
# =====================================
@st.cache_data(ttl=60)
def load_data_from_path(file_path, _mtime):
    df = pd.read_excel(file_path, sheet_name='Sheet1', header=1)
    return _process_df(df)

@st.cache_data
def load_data_from_bytes(file_bytes):
    df = pd.read_excel(io.BytesIO(file_bytes), sheet_name='Sheet1', header=1)
    return _process_df(df)

def _process_df(df):
    df = df.rename(columns={'User field 1 (10)': 'machine_no'})
    df = df[df['machine_no'].notna()].copy()
    df['total sah'] = pd.to_numeric(df['total sah'], errors='coerce').fillna(0)
    df['comp sah']  = pd.to_numeric(df['comp sah'],  errors='coerce').fillna(0)
    df['bal sah']   = pd.to_numeric(df['bal sah'],   errors='coerce').fillna(0)

    desc = (
        df.groupby('machine_no')['Work center description']
        .agg(lambda x: x.mode()[0] if not x.mode().empty else 'N/A')
        .reset_index()
        .rename(columns={'Work center description': 'machine_desc'})
    )
    summary = df.groupby('machine_no').agg(
        total_sah=('total sah', 'sum'),
        comp_sah=('comp sah',  'sum'),
        bal_sah=('bal sah',   'sum')
    ).reset_index()
    summary = summary.merge(desc, on='machine_no')
    summary['machine_no'] = summary['machine_no'].astype(str)
    summary = summary.sort_values('machine_no').reset_index(drop=True)
    return summary

# =====================================
# HELPER: Expected completion date
# =====================================
def calc_expected_date(remaining_hours, daily_capacity, start_dt,
                       skip_sat, skip_sun, breakdown_hrs, non_productive_hrs):
    if daily_capacity <= 0:
        return None, 0
    effective_capacity = max(0, daily_capacity - breakdown_hrs - non_productive_hrs)
    if effective_capacity <= 0:
        return None, 0
    days_needed = 0
    hours_left  = remaining_hours
    current     = start_dt
    while hours_left > 0:
        if skip_sat and current.weekday() == 5:
            current += timedelta(days=1)
            continue
        if skip_sun and current.weekday() == 6:
            current += timedelta(days=1)
            continue
        hours_left  -= effective_capacity
        days_needed += 1
        current     += timedelta(days=1)
    return (current - timedelta(days=1)), days_needed

# =====================================
# PAGE TITLE
# =====================================
st.markdown(
    "<h2 style='text-align:center; margin-bottom:0.2rem'>🏭 Production Planner Dashboard</h2>",
    unsafe_allow_html=True
)

# =====================================
# SIDEBAR
# =====================================
with st.sidebar:

    st.header("📂 Data Source")
    data_mode = st.radio("Mode", ["📁 Live File (Auto-Refresh)", "⬆️ Manual Upload"], index=0)

    summary      = None
    data_source_label = ""

    if data_mode == "📁 Live File (Auto-Refresh)":
        st.markdown("**File Path**")
        live_path = st.text_input(
            "Full path to your COOIS Excel file",
            value=r"C:\Users\YourName\Downloads\COOIS_live.xlsx",
            help="Paste the full path to the file that SAP exports automatically. The dashboard will auto-refresh."
        )
        refresh_interval = st.selectbox(
            "Auto-Refresh Every",
            options=[1, 2, 5, 10, 15, 30],
            index=2,
            format_func=lambda x: f"{x} minute{'s' if x > 1 else ''}"
        )

        if os.path.exists(live_path):
            mtime = os.path.getmtime(live_path)
            last_modified = datetime.fromtimestamp(mtime).strftime("%d %b %Y, %H:%M:%S")
            summary = load_data_from_path(live_path, mtime)
            data_source_label = f"📁 {os.path.basename(live_path)}"
            st.success(f"✅ File found!\n\n🕐 Last modified: **{last_modified}**")
            st.caption(f"⟳ Auto-refreshing every {refresh_interval} min")
        else:
            st.error("❌ File not found at that path.\n\nCheck the path or switch to Manual Upload.")

    else:
        uploaded_file = st.file_uploader(
            "Upload COOIS Excel File",
            type=["xlsx", "xls"],
            help="Upload the latest COOIS export whenever data changes."
        )
        st.caption("💡 Upload a new file anytime your data changes — no restarts needed!")
        if uploaded_file is not None:
            file_bytes = uploaded_file.read()
            summary = load_data_from_bytes(file_bytes)
            data_source_label = uploaded_file.name
            st.success(f"✅ Loaded: **{uploaded_file.name}**")

    st.divider()
    st.header("⚙️ Production Settings")
    start_date           = st.date_input("Schedule Start Date", datetime.today())
    daily_capacity       = st.number_input("Daily Capacity (hrs)", value=18.0, min_value=0.1)
    st.subheader("Manual Provision Hours")
    breakdown_hours      = st.number_input("Breakdown Hours",      value=0.0, min_value=0.0)
    non_productive_hours = st.number_input("Non Productive Hours", value=1.0, min_value=0.0)
    skip_sat = st.checkbox("Skip Saturday", value=True)
    skip_sun = st.checkbox("Skip Sunday",   value=True)
    st.button("🚀 Run Schedule", use_container_width=True)

# =====================================
# GUARD: Must have data
# =====================================
if summary is None:
    st.markdown("""
    <div style='text-align:center; padding: 60px 20px;'>
        <h1>📊</h1>
        <h3>Welcome to Production Planner</h3>
        <p style='color:gray;'>
            Choose <b>Live File</b> mode and set your file path for real-time monitoring,<br>
            or use <b>Manual Upload</b> to upload an Excel file from the sidebar.
        </p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

all_machines = summary['machine_no'].tolist()

# =====================================
# LIVE MODE: show last-refreshed time + schedule next refresh
# =====================================
if data_mode == "📁 Live File (Auto-Refresh)" and os.path.exists(live_path):
    now_str = datetime.now().strftime("%d %b %Y, %H:%M:%S")
    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.caption(f"🟢 **Live Mode** — Data from `{os.path.basename(live_path)}` &nbsp;|&nbsp; Dashboard refreshed at **{now_str}**")
    with col_b:
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    # Schedule auto rerun
    time.sleep(refresh_interval * 60)
    st.cache_data.clear()
    st.rerun()

# =====================================
# TABS
# =====================================
tab1, tab2 = st.tabs(["📊 Dashboard", "📅 Machine Availability"])

# =====================================
# DASHBOARD TAB
# =====================================
with tab1:

    col1, col2 = st.columns([4, 1])
    with col1:
        machine = st.selectbox("Machine No.", all_machines)
    with col2:
        st.write("")
        st.button("Check", use_container_width=True)

    row = summary[summary['machine_no'] == str(machine)]

    if row.empty:
        st.warning("No data found for selected machine.")
    else:
        row = row.iloc[0]

        total_hours     = round(float(row['total_sah']), 2)
        completed_hours = round(float(row['comp_sah']),  2)
        remaining_hours = round(float(row['bal_sah']),   2)
        machine_type    = row['machine_desc']
        completion_pct  = (completed_hours / total_hours * 100) if total_hours > 0 else 0.0

        expected_dt, days_required = calc_expected_date(
            remaining_hours, daily_capacity,
            datetime.combine(start_date, datetime.min.time()),
            skip_sat, skip_sun, breakdown_hours, non_productive_hours
        )
        expected_date = expected_dt.strftime("%Y-%m-%d") if expected_dt else "N/A"

        today = datetime.today().date()
        if remaining_hours <= 0:
            status = "FREE"
        elif expected_dt and expected_dt.date() < today:
            status = "FREE"
            completion_pct = 100.0
        else:
            status = "BUSY"

        st.markdown(f"#### Machine Type → {machine_type}")
        st.divider()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Hours Left To Complete", f"{remaining_hours:.2f} hrs")
        with col2:
            st.info(f"**Expected Completion Date**\n\n### {expected_date}")
        with col3:
            st.success(
                f"**Work Completed So Far**\n\n"
                f"### {completion_pct:.1f}%\n\n"
                f"✅ Done: {completed_hours:.2f} hrs \u2001 ⏳ Left: {remaining_hours:.2f} hrs"
            )

        st.divider()

        col1, col2 = st.columns(2)
        with col1:
            if status == "BUSY":
                st.error("**Current Status**\n\n# 🔴 BUSY")
            else:
                st.success("**Current Status**\n\n# 🟢 FREE")
        with col2:
            st.warning(f"**Days To Complete**\n\n# {days_required} Days")

# =====================================
# MACHINE AVAILABILITY TAB
# =====================================
with tab2:
    st.subheader("📅 Machine Availability")
    st.caption("Calculated using the Production Settings from the sidebar.")
    st.divider()

    start_dt = datetime.combine(start_date, datetime.min.time())

    today = datetime.today().date()
    free_date_rows = []
    for _, mrow in summary.iterrows():
        bal = float(mrow['bal_sah'])
        if bal <= 0:
            free_date_rows.append({
                'machine_no':   mrow['machine_no'],
                'machine_desc': mrow['machine_desc'],
                'bal_sah':      bal,
                'free_date':    None,
                'days_needed':  0,
                'status':       'FREE'
            })
        else:
            free_dt, days = calc_expected_date(
                bal, daily_capacity, start_dt,
                skip_sat, skip_sun, breakdown_hours, non_productive_hours
            )
            # If completion date already passed, treat as FREE
            if free_dt and free_dt.date() < today:
                free_date_rows.append({
                    'machine_no':   mrow['machine_no'],
                    'machine_desc': mrow['machine_desc'],
                    'bal_sah':      bal,
                    'free_date':    free_dt,
                    'days_needed':  days,
                    'status':       'FREE'
                })
            else:
                free_date_rows.append({
                    'machine_no':   mrow['machine_no'],
                    'machine_desc': mrow['machine_desc'],
                    'bal_sah':      bal,
                    'free_date':    free_dt,
                    'days_needed':  days,
                    'status':       'BUSY'
                })

    free_list = [r for r in free_date_rows if r['status'] == 'FREE']
    busy_list = sorted(
        [r for r in free_date_rows if r['status'] == 'BUSY'],
        key=lambda x: x['free_date'] if x['free_date'] else datetime.max
    )

    # Build combined table rows: free first, then busy sorted by free date
    all_rows = free_list + busy_list

    table_data = []
    for r in all_rows:
        free_date_str = r['free_date'].strftime("%d %b %Y (%A)") if r['free_date'] else "—"
        bal_str       = f"{r['bal_sah']:.2f}" if r['bal_sah'] > 0 else "—"
        days_str      = str(r['days_needed']) if r['days_needed'] > 0 else "—"
        table_data.append({
            'Machine No.'        : r['machine_no'],
            'Machine Type'       : r['machine_desc'],
            'Status'             : '🟢 FREE' if r['status'] == 'FREE' else '🔴 BUSY',
            'Hrs Remaining'      : bal_str,
            'Days Needed'        : days_str,
            'Estimated Free Date': free_date_str,
        })

    df_table = pd.DataFrame(table_data)

    def color_rows(row):
        if '🟢' in row['Status']:
            return ['background-color:#d4edda; color:#155724'] * len(row)
        else:
            return ['background-color:#f8d7da; color:#721c24'] * len(row)

    styled = df_table.style.apply(color_rows, axis=1)
    st.dataframe(styled, use_container_width=True, hide_index=True)