
from io import BytesIO
from pathlib import Path
import smtplib
from email.message import EmailMessage

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

st.set_page_config(
    page_title="Pete Buchanan Golf | Master Fitter Pro",
    page_icon="⛳",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# -----------------------------
# iPad-friendly styling
# -----------------------------
st.markdown("""
<style>
.block-container {
    max-width: 1180px;
    padding-top: 1rem;
    padding-bottom: 2rem;
}
h1, h2, h3 { line-height: 1.15; }
div[data-testid="stMetric"] {
    background: #f7f7f7;
    border: 1px solid #d8d8d8;
    border-radius: 16px;
    padding: 14px 16px;
}
.stButton > button, .stDownloadButton > button {
    width: 100%;
    min-height: 3rem;
    border-radius: 12px;
    font-weight: 700;
}
div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div,
textarea {
    min-height: 3rem;
}
.fit-card {
    border: 1px solid #d8d8d8;
    border-radius: 18px;
    padding: 1rem 1rem 0.75rem 1rem;
    background: #ffffff;
}
.hero {
    border: 1px solid #111;
    border-radius: 20px;
    padding: 1rem 1.25rem;
    background: linear-gradient(180deg, #111 0%, #222 100%);
    color: white;
    margin-bottom: 1rem;
}
.hero p {
    margin: 0.25rem 0 0 0;
    color: #d7d7d7;
}
.small-note {
    color: #666;
    font-size: 0.92rem;
}
</style>
""", unsafe_allow_html=True)

logo_path = Path("logo.png")

# -----------------------------
# helpers
# -----------------------------
def valid_email(value: str) -> bool:
    return bool(value) and ("@" in value) and ("." in value.split("@")[-1])

def append_lead_to_csv(row: dict, filename: str = "saved_leads.csv"):
    existing = pd.read_csv(filename) if Path(filename).exists() else pd.DataFrame()
    df = pd.concat([existing, pd.DataFrame([row])], ignore_index=True)
    df.drop_duplicates(subset=["Student Name", "Email"], inplace=True)
    df.to_csv(filename, index=False)

def append_lead_to_google_sheet(row: dict):
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        if "gcp_service_account" not in st.secrets or "google_sheet_name" not in st.secrets:
            return False, "Google Sheets not configured."

        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=scopes,
        )
        client = gspread.authorize(creds)
        sheet = client.open(st.secrets["google_sheet_name"]).sheet1

        headers = list(row.keys())
        if not sheet.get_all_values():
            sheet.append_row(headers)
        sheet.append_row([str(row.get(h, "")) for h in headers])
        return True, "Saved to Google Sheets."
    except Exception as e:
        return False, f"Google Sheets save skipped: {e}"

def send_email_with_pdf(to_email: str, student_name: str, pdf_bytes: bytes):
    try:
        if "smtp" not in st.secrets:
            return False, "Email not configured."

        smtp_cfg = st.secrets["smtp"]
        msg = EmailMessage()
        msg["Subject"] = f"Pete Buchanan Golf Fitting Report | {student_name}"
        msg["From"] = smtp_cfg["from_email"]
        msg["To"] = to_email
        msg.set_content(
            f"""Hi {student_name},

Attached is your Pete Buchanan Golf fitting report.

Thanks,
Pete Buchanan Golf
"""
        )
        msg.add_attachment(
            pdf_bytes,
            maintype="application",
            subtype="pdf",
            filename=f"{student_name.replace(' ', '_')}_Pete_Buchanan_Fit_Report.pdf",
        )

        with smtplib.SMTP(smtp_cfg["server"], int(smtp_cfg["port"])) as server:
            server.starttls()
            server.login(smtp_cfg["username"], smtp_cfg["password"])
            server.send_message(msg)
        return True, "Email sent."
    except Exception as e:
        return False, f"Email send skipped: {e}"

# -----------------------------
# session state
# -----------------------------
if "leads" not in st.session_state:
    st.session_state.leads = []
if "email_status" not in st.session_state:
    st.session_state.email_status = ""
if "sheet_status" not in st.session_state:
    st.session_state.sheet_status = ""

# -----------------------------
# branding
# -----------------------------
st.markdown('<div class="hero">', unsafe_allow_html=True)
top_logo, top_title = st.columns([0.18, 0.82], gap="medium")
with top_logo:
    if logo_path.exists():
        st.image(str(logo_path), width=110)
with top_title:
    st.title("⛳ The Perfect Fit")
    st.markdown("**Pete Buchanan Golf | Master Spec & Yardage Sheet Pro**")
    st.markdown('<p>iPad-optimized Tour Fitting System</p>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# -----------------------------
# top quick settings
# -----------------------------
st.subheader("Player Setup")

q1, q2, q3, q4 = st.columns(4)
with q1:
    name = st.text_input("Student Name", "New Client")
with q2:
    email = st.text_input("Client Email", placeholder="name@example.com")
with q3:
    fitting_mode = st.segmented_control("Fitting Mode", ["7-Iron Fit", "Driver Fit"], default="7-Iron Fit")
with q4:
    bag_setup = st.segmented_control("Bag Setup", ["Long Irons", "Hybrids", "Combo Set"], default="Combo Set")

if fitting_mode is None:
    fitting_mode = "7-Iron Fit"
if bag_setup is None:
    bag_setup = "Combo Set"

st.markdown('<div class="small-note">This layout is optimized for iPad touch use. Open in Safari and add it to your Home Screen after deployment.</div>', unsafe_allow_html=True)
st.divider()

# -----------------------------
# inputs
# -----------------------------
left_inputs, right_inputs = st.columns(2, gap="large")

with left_inputs:
    st.markdown('<div class="fit-card">', unsafe_allow_html=True)
    st.markdown("### Player Measurements")
    wtf = st.number_input("Wrist-to-Floor (in)", min_value=28.0, max_value=42.0, value=34.0, step=0.25)
    hand_len = st.number_input("Hand Length (in)", min_value=5.5, max_value=10.5, value=7.5, step=0.25)
    tempo = st.selectbox("Tempo", ["Smooth", "Moderate", "Aggressive"])
    miss = st.selectbox("Miss Tendency", ["Straight", "Hook/Draw", "Slice/Fade"])
    session_notes = st.text_area("Session Notes", height=180, placeholder="Strike pattern, feels, tendencies, build notes, next step...")
    st.markdown('</div>', unsafe_allow_html=True)

with right_inputs:
    st.markdown('<div class="fit-card">', unsafe_allow_html=True)
    st.markdown("### TrackMan Data")

    if fitting_mode == "7-Iron Fit":
        speed_label = "7i Club Speed (mph)"
        carry_label = "7i Carry Distance (yds)"
        default_speed = 80.0
        default_ball_speed = 115.0
        default_launch = 16.0
        default_spin = 5500
        default_carry = 150
        default_peak = 90
        default_descent = 45.0
        default_attack = -3.0
    else:
        speed_label = "Driver Club Speed (mph)"
        carry_label = "Driver Carry Distance (yds)"
        default_speed = 100.0
        default_ball_speed = 145.0
        default_launch = 13.0
        default_spin = 2400
        default_carry = 240
        default_peak = 95
        default_descent = 36.0
        default_attack = 2.0

    tm1, tm2 = st.columns(2)
    with tm1:
        club_speed = st.number_input(speed_label, min_value=50.0, max_value=140.0, value=default_speed, step=0.5)
        ball_speed = st.number_input("Ball Speed (mph)", min_value=60.0, max_value=220.0, value=default_ball_speed, step=0.5)
        launch_angle = st.number_input("Launch Angle (°)", min_value=0.0, max_value=40.0, value=default_launch, step=0.1)
        spin_rate = st.number_input("Spin Rate (rpm)", min_value=500, max_value=12000, value=default_spin, step=50)
    with tm2:
        attack_a = st.number_input("Attack Angle (°)", min_value=-10.0, max_value=10.0, value=default_attack, step=0.1)
        carry = st.number_input(carry_label, min_value=50, max_value=350, value=default_carry, step=1)
        peak_height = st.number_input("Peak Height (ft)", min_value=20, max_value=200, value=default_peak, step=1)
        descent_angle = st.number_input("Descent Angle (°)", min_value=15.0, max_value=70.0, value=default_descent, step=0.1)

    offline = st.slider("Offline Dispersion (yds)", min_value=0.0, max_value=60.0, value=8.0, step=0.5)
    st.markdown('</div>', unsafe_allow_html=True)

# -----------------------------
# calculations
# -----------------------------
base_7i_len = round(37.0 + ((wtf - 34.0) * 0.25), 2)

if wtf < 31:
    lie = "2° Flat"
elif wtf < 33:
    lie = "1° Flat"
elif wtf <= 35:
    lie = "Standard"
elif wtf < 37:
    lie = "1° Upright"
else:
    lie = "2° Upright"

if hand_len < 6.5:
    grip = "Undersize"
elif hand_len < 7.5:
    grip = "Standard"
elif hand_len < 8.5:
    grip = "Midsize"
else:
    grip = "Jumbo"

if miss == "Hook/Draw":
    grip = f"{grip} (+1 extra wrap)"

if fitting_mode == "7-Iron Fit":
    shaft_flex = "Senior / A Flex" if club_speed < 65 else "Regular Flex" if club_speed < 75 else "Stiff Flex" if club_speed < 85 else "X-Stiff"
    shaft_weight = "50–60g" if club_speed < 65 else "60–70g" if club_speed < 75 else "70–80g" if club_speed < 85 else "80g+"
else:
    shaft_flex = "Regular Flex" if club_speed < 85 else "Stiff Flex" if club_speed < 97 else "X-Stiff" if club_speed < 108 else "TX / Tour X"
    shaft_weight = "50–60g" if club_speed < 85 else "60–70g" if club_speed < 97 else "70–80g" if club_speed < 108 else "75–85g"

driver_loft = "10.5°–12°" if attack_a < 0 else "8°–9°" if attack_a > 3 else "9°–10.5°"
driver_length = '45.5"' if tempo == "Smooth" else '45.0"' if tempo == "Moderate" else '44.5"'
wedge_bounce = "High Bounce (12°–14°)" if attack_a < -2 else "Low Bounce (6°–8°)" if attack_a > 2 else "Mid Bounce (8°–10°)"

smash = round(ball_speed / club_speed, 2) if club_speed > 0 else 0

if fitting_mode == "7-Iron Fit":
    launch_status = "Optimal" if 14 <= launch_angle <= 20 else ("Too Low" if launch_angle < 14 else "Too High")
    spin_status = "Optimal" if 4500 <= spin_rate <= 7000 else ("Too Low" if spin_rate < 4500 else "Too High")
    peak_status = "Optimal" if 70 <= peak_height <= 110 else ("Too Low" if peak_height < 70 else "Too High")
    descent_status = "Optimal" if 42 <= descent_angle <= 50 else ("Too Shallow" if descent_angle < 42 else "Too Steep")
else:
    launch_status = "Optimal" if 10 <= launch_angle <= 16 else ("Too Low" if launch_angle < 10 else "Too High")
    spin_status = "Optimal" if 1800 <= spin_rate <= 3200 else ("Too Low" if spin_rate < 1800 else "Too High")
    peak_status = "Optimal" if 80 <= peak_height <= 120 else ("Too Low" if peak_height < 80 else "Too High")
    descent_status = "Optimal" if 30 <= descent_angle <= 42 else ("Too Shallow" if descent_angle < 30 else "Too Steep")

dispersion_status = "Tight" if offline <= 5 else "Playable" if offline <= 12 else "Needs Tightening"

fit_score = 100
fit_score -= 10 if launch_status != "Optimal" else 0
fit_score -= 10 if spin_status != "Optimal" else 0
fit_score -= 8 if peak_status != "Optimal" else 0
fit_score -= 8 if descent_status != "Optimal" else 0
fit_score -= 5 if dispersion_status == "Playable" else 12 if dispersion_status == "Needs Tightening" else 0
fit_score = max(fit_score, 55)

fit_label = "Tour Ready" if fit_score >= 92 else "Very Strong Fit" if fit_score >= 82 else "Playable Fit" if fit_score >= 72 else "Needs Optimization"

iron_anchor_carry = carry if fitting_mode == "7-Iron Fit" else max(110, int(carry - 90))

if bag_setup == "Long Irons":
    top_of_bag = [
        {"Club": "4-Iron", "Loft": "21°", "Length": round(base_7i_len + 1.5, 2), "Carry": int(iron_anchor_carry + 36)},
        {"Club": "5-Iron", "Loft": "24°", "Length": round(base_7i_len + 1.0, 2), "Carry": int(iron_anchor_carry + 24)},
    ]
elif bag_setup == "Hybrids":
    top_of_bag = [
        {"Club": "3-Hybrid", "Loft": "19°", "Length": round(base_7i_len + 2.0, 2), "Carry": int(iron_anchor_carry + 32)},
        {"Club": "4-Hybrid", "Loft": "22°", "Length": round(base_7i_len + 1.5, 2), "Carry": int(iron_anchor_carry + 25)},
    ]
else:
    top_of_bag = [
        {"Club": "3-Hybrid", "Loft": "19°", "Length": round(base_7i_len + 2.0, 2), "Carry": int(iron_anchor_carry + 32)},
        {"Club": "5-Iron", "Loft": "24°", "Length": round(base_7i_len + 1.0, 2), "Carry": int(iron_anchor_carry + 24)},
    ]

bag_data = [
    {"Club": "Driver", "Loft": driver_loft, "Length": round(base_7i_len + 8.25, 2), "Carry": int(iron_anchor_carry + 80)},
    {"Club": "3-Wood", "Loft": "15°", "Length": round(base_7i_len + 6.25, 2), "Carry": int(iron_anchor_carry + 55)},
    {"Club": "5-Wood", "Loft": "18°", "Length": round(base_7i_len + 5.25, 2), "Carry": int(iron_anchor_carry + 42)},
] + top_of_bag + [
    {"Club": "6-Iron", "Loft": "28°", "Length": round(base_7i_len + 0.5, 2), "Carry": int(iron_anchor_carry + 12)},
    {"Club": "7-Iron", "Loft": "32°", "Length": base_7i_len, "Carry": int(iron_anchor_carry)},
    {"Club": "8-Iron", "Loft": "36°", "Length": round(base_7i_len - 0.5, 2), "Carry": int(iron_anchor_carry - 12)},
    {"Club": "9-Iron", "Loft": "40°", "Length": round(base_7i_len - 1.0, 2), "Carry": int(iron_anchor_carry - 24)},
    {"Club": "PW", "Loft": "45°", "Length": round(base_7i_len - 1.5, 2), "Carry": int(iron_anchor_carry - 36)},
    {"Club": "GW", "Loft": "50°", "Length": round(base_7i_len - 1.75, 2), "Carry": int(iron_anchor_carry - 48)},
    {"Club": "SW", "Loft": "56°", "Length": round(base_7i_len - 1.75, 2), "Carry": int(iron_anchor_carry - 60)},
]

df = pd.DataFrame(bag_data)
gaps = []
for i in range(len(df) - 1):
    gap = df.loc[i, "Carry"] - df.loc[i + 1, "Carry"]
    gaps.append(gap)
gaps.append(None)
df["Gap to Next"] = gaps

def gap_rating(gap):
    if pd.isna(gap):
        return ""
    if 10 <= gap <= 15:
        return "Good"
    elif 8 <= gap <= 17:
        return "Playable"
    return "Check"

df["Gap Rating"] = df["Gap to Next"].apply(gap_rating)

insights = []
if fitting_mode == "7-Iron Fit":
    if spin_rate < 4500:
        insights.append("Spin is low for a 7-iron. Consider more loft, softer profile, or a more active tip section.")
    elif spin_rate > 7000:
        insights.append("Spin is high for a 7-iron. Consider less loft, stronger profile, or a lower-spin head/shaft pairing.")
    if launch_angle < 14:
        insights.append("Launch is low. Consider more loft, a softer shaft profile, or setup changes that improve dynamic loft.")
    elif launch_angle > 20:
        insights.append("Launch is high. Consider lower loft, stiffer tip profile, or a lower-launch head/shaft combination.")
else:
    if spin_rate < 1800:
        insights.append("Driver spin is low. Ball may fall out of the air. Consider more loft or a slightly softer profile.")
    elif spin_rate > 3200:
        insights.append("Driver spin is high. Consider less loft, lower-spin head settings, or a stiffer/lower-launch shaft.")
    if launch_angle < 10:
        insights.append("Driver launch is low. Consider adding loft, changing tee height, or using a shaft that helps launch.")
    elif launch_angle > 16:
        insights.append("Driver launch is high. Consider lower loft or a lower-launch profile.")

if offline > 12:
    insights.append("Dispersion is wide. Priority should be centered contact, tighter face delivery, and a more stable shaft/head combination.")
elif offline > 5:
    insights.append("Dispersion is playable, but there is room to tighten strike and directional control.")

insights.append("Bag setup is built around long irons at the top end." if bag_setup == "Long Irons" else "Bag setup is built around hybrids for easier launch and forgiveness." if bag_setup == "Hybrids" else "Bag setup uses a combo top end for blended launch and control.")

if session_notes.strip():
    insights.append(f"Session notes: {session_notes.strip()}")

# -----------------------------
# PDF helper
# -----------------------------
def make_pdf():
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = []

    if logo_path.exists():
        story.append(RLImage(str(logo_path), width=1.1 * inch, height=1.1 * inch))
        story.append(Spacer(1, 0.08 * inch))

    story.append(Paragraph("Pete Buchanan Golf", styles["Title"]))
    story.append(Paragraph("The Perfect Fit: Master Spec & Yardage Sheet Pro", styles["Heading2"]))
    story.append(Spacer(1, 0.15 * inch))

    summary_lines = [
        f"Student Name: {name}",
        f"Email: {email or 'Not provided'}",
        f"Fitting Mode: {fitting_mode}",
        f"Bag Setup: {bag_setup}",
        f"Wrist-to-Floor: {wtf} in",
        f"Hand Length: {hand_len} in",
        f"Club Speed: {club_speed}",
        f"Ball Speed: {ball_speed}",
        f"Launch Angle: {launch_angle}",
        f"Spin Rate: {spin_rate}",
        f"Carry Input: {carry}",
        f"Pete Buchanan Fit Score™: {fit_score} | {fit_label}",
    ]
    for line in summary_lines:
        story.append(Paragraph(line, styles["BodyText"]))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Build Recommendations", styles["Heading3"]))
    recs = [
        f"Lie Angle: {lie}",
        f"Grip: {grip}",
        f"Shaft Flex: {shaft_flex}",
        f"Shaft Weight: {shaft_weight}",
        f"Driver Loft: {driver_loft}",
        f"Driver Length: {driver_length}",
        f"Wedge Bounce: {wedge_bounce}",
    ]
    for line in recs:
        story.append(Paragraph(line, styles["BodyText"]))

    if session_notes.strip():
        story.append(Spacer(1, 0.15 * inch))
        story.append(Paragraph("Session Notes", styles["Heading3"]))
        story.append(Paragraph(session_notes.replace("\n", "<br/>"), styles["BodyText"]))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Bag Specifications", styles["Heading3"]))
    table_rows = [["Club", "Loft", "Length", "Carry", "Gap", "Rating"]]
    for _, row in df.iterrows():
        gap_val = "" if pd.isna(row["Gap to Next"]) else int(row["Gap to Next"])
        table_rows.append([
            str(row["Club"]), str(row["Loft"]), str(row["Length"]),
            str(row["Carry"]), str(gap_val), str(row["Gap Rating"])
        ])

    table = Table(table_rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.black),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
    ]))
    story.append(table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Tour Fitting Insights", styles["Heading3"]))
    for item in insights:
        story.append(Paragraph(f"• {item}", styles["BodyText"]))

    doc.build(story)
    return buffer.getvalue()

pdf_bytes = make_pdf()

# -----------------------------
# tabs
# -----------------------------
fit_tab, report_tab, lead_tab, sync_tab = st.tabs(["Fit Screen", "Pete Buchanan Fit Score™", "Lead Capture", "Pro Sync"])

with fit_tab:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("7i Length", f'{base_7i_len}"')
    m2.metric("Lie Angle", lie)
    m3.metric("Grip", grip)
    m4.metric("Fit Score", f"{fit_score} | {fit_label}")

    st.divider()
    left, right = st.columns([1.55, 1], gap="large")

    with left:
        st.markdown("### Professional Specifications")
        st.dataframe(df, use_container_width=True, hide_index=True, height=430)

    with right:
        st.markdown("### Core Build Recommendations")
        st.info(
            f"""
**Mode:** {fitting_mode}  
**Bag Setup:** {bag_setup}  
**Shaft Flex:** {shaft_flex}  
**Shaft Weight:** {shaft_weight}  
**Driver Loft:** {driver_loft}  
**Driver Length:** {driver_length}  
**Wedge Bounce:** {wedge_bounce}
"""
        )

        st.markdown("### TrackMan Performance")
        c1, c2 = st.columns(2)
        c1.metric("Smash", smash)
        c2.metric("Dispersion", dispersion_status)
        c3, c4 = st.columns(2)
        c3.metric("Launch", launch_status)
        c4.metric("Spin", spin_status)
        c5, c6 = st.columns(2)
        c5.metric("Peak", peak_status)
        c6.metric("Descent", descent_status)

    st.divider()
    st.markdown("### Bag Gapping Review")
    gap_review = df[["Club", "Carry", "Gap to Next", "Gap Rating"]]
    st.dataframe(gap_review, use_container_width=True, hide_index=True, height=360)
    st.caption("Target gap window is generally 10–15 yards between clubs.")

    st.markdown("### Tour Fitting Insights")
    for item in insights:
        st.write(f"- {item}")

with report_tab:
    st.markdown("## Pete Buchanan Fit Score™")
    score_left, score_right = st.columns([1, 1.3], gap="large")
    with score_left:
        st.metric("Fit Score™", fit_score)
        st.metric("Fit Label", fit_label)
        st.metric("Fitting Mode", fitting_mode)
        st.metric("Bag Setup", bag_setup)
    with score_right:
        st.success(
            f"""
**Player Summary**
- Student: **{name}**
- Lie Angle: **{lie}**
- Grip: **{grip}**
- Shaft Flex: **{shaft_flex}**
- Shaft Weight: **{shaft_weight}**
- Driver Loft: **{driver_loft}**
- Wedge Bounce: **{wedge_bounce}**
"""
        )
        if session_notes.strip():
            st.info(f"**Session Notes**\n\n{session_notes}")

    st.download_button(
        "📄 Download Branded PDF Report",
        data=pdf_bytes,
        file_name=f"{name.replace(' ', '_')}_Pete_Buchanan_Fit_Report.pdf",
        mime="application/pdf",
        use_container_width=True
    )

    export_df = df.copy()
    export_df["Student Name"] = name
    export_df["Email"] = email
    export_df["Fitting Mode"] = fitting_mode
    export_df["Bag Setup"] = bag_setup
    export_df["WTF"] = wtf
    export_df["Club Speed"] = club_speed
    export_df["Attack Angle"] = attack_a
    export_df["Hand Length"] = hand_len
    export_df["Tempo"] = tempo
    export_df["Miss Tendency"] = miss
    export_df["Ball Speed"] = ball_speed
    export_df["Launch Angle"] = launch_angle
    export_df["Spin Rate"] = spin_rate
    export_df["Carry Input"] = carry
    export_df["Peak Height"] = peak_height
    export_df["Descent Angle"] = descent_angle
    export_df["Offline Dispersion"] = offline
    export_df["Grip Recommendation"] = grip
    export_df["Lie Recommendation"] = lie
    export_df["Shaft Flex"] = shaft_flex
    export_df["Shaft Weight"] = shaft_weight
    export_df["Driver Loft Recommendation"] = driver_loft
    export_df["Driver Length Recommendation"] = driver_length
    export_df["Wedge Bounce Recommendation"] = wedge_bounce
    export_df["Fit Score"] = fit_score
    export_df["Fit Label"] = fit_label
    export_df["Session Notes"] = session_notes

    csv = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "💾 Download Full Spec Sheet (CSV)",
        data=csv,
        file_name=f"{name.replace(' ', '_')}_Tour_Fit_Sheet.csv",
        mime="text/csv",
        use_container_width=True
    )

with lead_tab:
    st.markdown("### Lead Capture")
    st.write("Save client name and email from each fitting to build your list.")
    b1, b2 = st.columns(2)
    with b1:
        if st.button("Save Lead", use_container_width=True):
            if name.strip() and valid_email(email.strip()):
                new_row = {
                    "Student Name": name.strip(),
                    "Email": email.strip(),
                    "Fitting Mode": fitting_mode,
                    "Bag Setup": bag_setup,
                    "Fit Score": fit_score,
                    "Fit Label": fit_label,
                    "Session Notes": session_notes.strip(),
                }
                st.session_state.leads.append(new_row)
                append_lead_to_csv(new_row)
                ok, msg = append_lead_to_google_sheet(new_row)
                st.session_state.sheet_status = msg
                st.success("Lead saved.")
            else:
                st.error("Enter a student name and a valid email address.")
    with b2:
        if st.session_state.leads and st.button("Clear Lead List", use_container_width=True):
            st.session_state.leads = []
            st.rerun()

    if st.session_state.sheet_status:
        st.caption(st.session_state.sheet_status)

    if st.session_state.leads:
        leads_df = pd.DataFrame(st.session_state.leads).drop_duplicates()
        st.dataframe(leads_df, use_container_width=True, hide_index=True, height=280)
        lead_csv = leads_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download Lead List (CSV)",
            data=lead_csv,
            file_name="pete_buchanan_golf_leads.csv",
            mime="text/csv",
            use_container_width=True
        )
    else:
        st.info("No leads saved yet.")

with sync_tab:
    st.markdown("### Pro Sync")
    st.write("Send the PDF to the client and save the lead to Google Sheets when credentials are configured.")
    if st.button("Email PDF to Client", use_container_width=True):
        if valid_email(email.strip()):
            ok, msg = send_email_with_pdf(email.strip(), name.strip() or "Client", pdf_bytes)
            st.session_state.email_status = msg
            st.success(msg) if ok else st.warning(msg)
        else:
            st.error("Enter a valid client email first.")

    if st.session_state.email_status:
        st.caption(st.session_state.email_status)

    st.markdown("#### Setup Notes")
    st.code(
"""# .streamlit/secrets.toml

[smtp]
server = "smtp.yourprovider.com"
port = 587
username = "your_username"
password = "your_password"
from_email = "you@yourdomain.com"

google_sheet_name = "Pete Buchanan Golf Leads"

[gcp_service_account]
type = "service_account"
project_id = "..."
private_key_id = "..."
private_key = "-----BEGIN PRIVATE KEY-----\\n...\\n-----END PRIVATE KEY-----\\n"
client_email = "..."
client_id = "..."
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "..."
""",
        language="toml"
    )
