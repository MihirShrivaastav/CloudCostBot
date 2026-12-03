import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analysis.analyzer import (
    ZSCORE_THRESHOLD,
    compute_daily_baseline,
    compute_weekly_totals,
    detect_daily_spikes,
    load_cost_data,
)
from ingestion.mock_data import save_mock_data

DATA_PATH = "data/raw_costs.json"
if not os.path.exists(DATA_PATH):
    save_mock_data()

st.set_page_config(
    page_title="CloudCostBot",
    page_icon="▣",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Design tokens ─────────────────────────────────────────────
# Neutral dark surfaces, one accent, status colors reserved for
# severity only. Categorical slots are a CVD-validated dark-mode set.
PAGE = "#0b0b0b"
SURFACE = "#141414"
RAISED = "#1c1c1c"
LINE = "#262626"
AXIS = "#3a3a3a"
TEXT = "#efefef"
MUTED = "#9c9c9c"
ACCENT = "#338ced"
UP_BAD = "#eb6263"
DOWN_GOOD = "#53c556"

SEVERITY = {
    "P1": {"label": "Critical", "color": "#dc3c3d"},
    "P2": {"label": "Serious", "color": "#f18a59"},
    "P3": {"label": "Warning", "color": "#fbb315"},
}

CATEGORICAL = [
    "#338ced", "#e76624", "#00a888", "#d28e05",
    "#e24d8b", "#0aac23", "#9887ef", "#eb6263",
]

# Typical savings as a share of the service's monthly spend (low, high).
PLAYBOOK = {
    "Amazon EC2": (
        "Move steady workloads to Savings Plans or Reserved Instances and "
        "right-size instances running under 40% CPU.", 0.25, 0.40),
    "Amazon RDS": (
        "Right-size the instance class, or move bursty databases to "
        "Aurora Serverless v2. Delete manual snapshots past retention.",
        0.15, 0.30),
    "Amazon S3": (
        "Enable Intelligent-Tiering and add lifecycle rules to expire "
        "incomplete multipart uploads.", 0.20, 0.40),
    "AWS Data Transfer": (
        "Add VPC gateway endpoints for S3/DynamoDB and keep traffic "
        "inside one region where possible.", 0.15, 0.30),
    "Amazon CloudFront": (
        "Remove idle distributions and raise cache TTLs on static "
        "assets to cut origin fetches.", 0.10, 0.25),
    "Amazon DynamoDB": (
        "Switch spiky tables to on-demand capacity; turn on TTL for "
        "stale items.", 0.15, 0.35),
    "AWS Lambda": (
        "Tune memory with Power Tuning and move to arm64 (Graviton) "
        "for ~20% lower duration cost.", 0.15, 0.25),
}


def short_name(service: str) -> str:
    return service.replace("Amazon ", "").replace("AWS ", "")


def money(v: float, decimals: int = 2) -> str:
    return f"${v:,.{decimals}f}"


# ── Styles ────────────────────────────────────────────────────
st.html(f"""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  html, body, .stApp, [class*="css"], .stMarkdown, button, input {{
      font-family: 'Inter', system-ui, sans-serif;
  }}
  .stApp {{ background: {PAGE}; }}
  .block-container {{ padding-top: 2.5rem; padding-bottom: 3rem; max-width: 1400px; }}
  header[data-testid="stHeader"] {{ background: transparent; }}

  /* Header */
  .cc-eyebrow {{
      font-size: .75rem; font-weight: 600; color: {ACCENT};
      letter-spacing: .08em; text-transform: uppercase; margin-bottom: .35rem;
  }}
  .cc-title {{
      font-size: 1.75rem; font-weight: 700; color: {TEXT};
      letter-spacing: -.02em; line-height: 1.2; margin: 0;
  }}
  .cc-meta {{
      font-family: 'JetBrains Mono', monospace; font-size: .72rem;
      color: {MUTED}; margin-top: .45rem;
  }}
  .cc-meta b {{ color: {TEXT}; font-weight: 500; }}

  /* Bordered containers become cards */
  div[class*="st-key-card"] {{
      background: {SURFACE};
  }}
  div[data-testid="stMetric"] {{ background: {SURFACE}; }}
  div[data-testid="stMetricLabel"] p {{ color: {MUTED}; font-size: .8rem; font-weight: 500; }}
  div[data-testid="stMetricValue"] {{ font-weight: 600; letter-spacing: -.02em; }}

  .cc-h {{
      font-size: .95rem; font-weight: 600; color: {TEXT}; margin: 0 0 .15rem 0;
  }}
  .cc-sub {{ font-size: .78rem; color: {MUTED}; margin: 0 0 .5rem 0; }}

  /* Budget card */
  .cc-big {{ font-size: 1.6rem; font-weight: 600; color: {TEXT}; letter-spacing: -.02em; }}
  .cc-of {{ font-size: .85rem; color: {MUTED}; margin-left: .35rem; }}
  .cc-bar {{ height: 8px; background: {RAISED}; border-radius: 4px; position: relative; margin: .8rem 0 .4rem; overflow: hidden; }}
  .cc-bar > span {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 4px; }}
  .cc-bar-legend {{ display: flex; justify-content: space-between; font-size: .72rem; color: {MUTED}; }}
  .cc-status {{
      display: inline-flex; align-items: center; gap: .4rem; font-size: .78rem;
      font-weight: 600; padding: .2rem .55rem; border-radius: 999px;
      border: 1px solid currentColor; margin-top: .8rem;
  }}

  /* Key-value rows */
  .cc-kv {{ display: flex; justify-content: space-between; padding: .55rem 0;
            border-top: 1px solid {LINE}; font-size: .84rem; }}
  .cc-kv span:first-child {{ color: {MUTED}; }}
  .cc-kv span:last-child {{ color: {TEXT}; font-variant-numeric: tabular-nums; font-weight: 500; }}

  /* Movers */
  .cc-mover {{ display: grid; grid-template-columns: 1fr auto auto; gap: .75rem;
               align-items: baseline; padding: .55rem 0; border-top: 1px solid {LINE};
               font-size: .84rem; }}
  .cc-mover .name {{ color: {TEXT}; }}
  .cc-mover .abs {{ color: {MUTED}; font-variant-numeric: tabular-nums; }}
  .cc-mover .pct {{ font-weight: 600; font-variant-numeric: tabular-nums; min-width: 4.5rem; text-align: right; }}

  /* Severity pill */
  .cc-pill {{ display: inline-block; font-size: .72rem; font-weight: 600;
              padding: .12rem .5rem; border-radius: 999px; border: 1px solid currentColor; }}

  /* Recommendation cards */
  .cc-rec-head {{ display: flex; justify-content: space-between; align-items: baseline; }}
  .cc-rec-name {{ font-weight: 600; color: {TEXT}; font-size: .95rem; }}
  .cc-rec-spend {{ font-size: .78rem; color: {MUTED}; font-variant-numeric: tabular-nums; }}
  .cc-rec-tip {{ font-size: .84rem; color: {TEXT}; line-height: 1.55; margin: .6rem 0 .8rem; opacity: .9; }}
  .cc-rec-save {{ font-size: .82rem; color: {DOWN_GOOD}; font-weight: 600; }}

  /* Tabs */
  button[data-baseweb="tab"] p {{ font-size: .9rem; font-weight: 500; }}
  div[data-baseweb="tab-highlight"] {{ background-color: {ACCENT}; }}

  /* Sidebar */
  section[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {LINE}; }}
  .cc-side-brand {{ font-weight: 700; font-size: 1.05rem; color: {TEXT}; }}
  .cc-side-meta {{ font-size: .75rem; color: {MUTED}; line-height: 1.6; }}
  .cc-side-label {{ font-size: .7rem; font-weight: 600; color: {MUTED}; text-transform: uppercase;
                    letter-spacing: .08em; margin: 1.25rem 0 .4rem; }}

  .cc-footer {{ font-size: .72rem; color: {MUTED}; text-align: center; padding-top: 2rem; }}
</style>
""")


# ── Plotly base ───────────────────────────────────────────────
PLOT_CONFIG = {"displayModeBar": False}


def base_layout(height: int, **extra) -> dict:
    layout = dict(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", color=MUTED, size=12),
        margin=dict(l=0, r=8, t=8, b=0),
        xaxis=dict(showgrid=False, linecolor=AXIS, ticks="", tickfont=dict(color=MUTED)),
        yaxis=dict(showgrid=True, gridcolor=LINE, gridwidth=1, zeroline=False,
                   tickprefix="$", tickfont=dict(color=MUTED), rangemode="tozero"),
        hoverlabel=dict(bgcolor=RAISED, bordercolor=AXIS,
                        font=dict(family="Inter, sans-serif", color=TEXT, size=12)),
        showlegend=False,
    )
    layout.update(extra)
    return layout


# ── Data ──────────────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_daily() -> pd.DataFrame:
    return compute_daily_baseline(load_cost_data(DATA_PATH))


@st.cache_data(ttl=300)
def load_spikes(threshold: float) -> pd.DataFrame:
    return detect_daily_spikes(load_cost_data(DATA_PATH), threshold)


@st.cache_data(ttl=300)
def load_weekly() -> pd.DataFrame:
    return compute_weekly_totals(load_cost_data(DATA_PATH))


daily_all = load_daily()
weekly_all = load_weekly()
data_start = daily_all["date"].min()
anchor = daily_all["date"].max()

# Color follows the service, ranked once by all-time spend, so filtering
# never repaints the survivors.
services_ranked = (
    daily_all.groupby("service")["cost_usd"].sum()
    .sort_values(ascending=False).index.tolist()
)
SERVICE_COLOR = {s: CATEGORICAL[i % len(CATEGORICAL)]
                 for i, s in enumerate(services_ranked)}


# ── Sidebar: settings ─────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="cc-side-brand">CloudCostBot</div>'
                '<div class="cc-side-meta">AWS cost monitoring &amp; anomaly detection</div>',
                unsafe_allow_html=True)

    st.markdown('<div class="cc-side-label">Monthly budget</div>', unsafe_allow_html=True)
    budget = st.number_input(
        "Monthly budget (USD)", min_value=0.0, value=1200.0, step=50.0,
        format="%.0f", label_visibility="collapsed",
        help="Used for the month-end forecast and budget status.",
    )

    st.markdown('<div class="cc-side-label">Detection sensitivity</div>', unsafe_allow_html=True)
    threshold = st.slider(
        "Z-score threshold", min_value=2.0, max_value=4.0,
        value=float(ZSCORE_THRESHOLD), step=0.25,
        help="A day is flagged when its cost sits this many standard "
             "deviations above the service's 14-day rolling baseline. "
             "Lower = more sensitive.",
    )

    st.markdown('<div class="cc-side-label">How detection works</div>', unsafe_allow_html=True)
    st.markdown(f"""
<div class="cc-side-meta">
Each service gets a 14-day rolling baseline (today excluded).
Days above the threshold are flagged, then graded by z-score:<br><br>
<span style="color:{SEVERITY['P1']['color']}">●</span> P1 Critical &nbsp;z ≥ 3.5<br>
<span style="color:{SEVERITY['P2']['color']}">●</span> P2 Serious &nbsp;z ≥ 2.5<br>
<span style="color:{SEVERITY['P3']['color']}">●</span> P3 Warning &nbsp;z ≥ 2.0<br><br>
Weekly digest posts to Slack every Monday 09:00 UTC.
</div>""", unsafe_allow_html=True)

    st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
    if st.button("Reload data", width="stretch"):
        st.cache_data.clear()
        st.rerun()


# ── Header + controls ─────────────────────────────────────────
head_l, head_r = st.columns([3, 2], vertical_alignment="bottom")
with head_l:
    st.markdown(
        f'<div class="cc-eyebrow">CloudCostBot</div>'
        f'<div class="cc-title">AWS spend overview</div>'
        f'<div class="cc-meta">DATA <b>{data_start:%b %d}</b> – <b>{anchor:%b %d, %Y}</b>'
        f' · {len(services_ranked)} SERVICES · SOURCE AWS COST EXPLORER</div>',
        unsafe_allow_html=True,
    )
with head_r:
    ctrl_period, ctrl_services = st.columns([1.3, 1], vertical_alignment="bottom")
    with ctrl_period:
        period_label = st.segmented_control(
            "Period", ["7D", "30D", "90D"], default="30D",
            required=True, label_visibility="collapsed",
        )
    with ctrl_services:
        with st.popover("Services", width="stretch"):
            selected = st.multiselect(
                "Services", services_ranked, default=services_ranked,
                format_func=short_name,
            )
if not selected:
    st.info("Select at least one service to see spend.")
    st.stop()

period_days = {"7D": 7, "30D": 30, "90D": 90}[period_label]
start = anchor - pd.Timedelta(days=period_days - 1)
prev_start = start - pd.Timedelta(days=period_days)
has_prev = prev_start >= data_start

daily_sel = daily_all[daily_all["service"].isin(selected)]
cur = daily_sel[daily_sel["date"] >= start]
prev = daily_sel[(daily_sel["date"] >= prev_start) & (daily_sel["date"] < start)]

daily_total = daily_sel.groupby("date")["cost_usd"].sum()
cur_total = daily_total[daily_total.index >= start]

spikes_all = load_spikes(threshold)
spikes_sel = spikes_all[spikes_all["service"].isin(selected)]
spikes_cur = spikes_sel[spikes_sel["date"] >= start]


# ── KPIs ──────────────────────────────────────────────────────
spend = cur["cost_usd"].sum()
spend_prev = prev["cost_usd"].sum() if has_prev else None
avg_daily = spend / period_days

last7 = daily_total[daily_total.index > anchor - pd.Timedelta(days=7)]
run_rate = last7.mean()
month_start = anchor.replace(day=1)
mtd = daily_total[daily_total.index >= month_start].sum()
remaining_days = anchor.days_in_month - anchor.day
forecast = mtd + run_rate * remaining_days

p1_count = int((spikes_cur["severity"] == "P1").sum())
excess_cur = float(spikes_cur["excess_usd"].sum()) if not spikes_cur.empty else 0.0


def pct_delta(now: float, before: float | None) -> str | None:
    if before is None or before == 0:
        return None
    return f"{(now - before) / before:+.1%}"


spark = cur_total.round(2).tolist()
mtd_curve = daily_total[daily_total.index >= month_start].cumsum().round(2).tolist()
spike_counts = (
    spikes_cur.groupby("date").size()
    .reindex(cur_total.index, fill_value=0).tolist()
)
st.markdown('<div style="height:1.25rem"></div>', unsafe_allow_html=True)
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.metric(
        f"Spend · last {period_days} days", money(spend),
        delta=pct_delta(spend, spend_prev), delta_color="inverse",
        delta_description=f"vs prior {period_days}d" if has_prev else None,
        chart_data=spark, chart_type="area", border=True,
        help=None if has_prev else "Not enough history to compare a 90-day window.",
    )
with k2:
    st.metric(
        "Average daily spend", money(avg_daily),
        delta=pct_delta(avg_daily, spend_prev / period_days if has_prev else None),
        delta_color="inverse",
        delta_description=f"vs prior {period_days}d" if has_prev else None,
        chart_data=last7.round(2).tolist(), chart_type="bar", border=True,
        help="Sparkline shows the last 7 days.",
    )
with k3:
    over = forecast - budget
    st.metric(
        f"{anchor:%B} forecast", money(forecast, 0),
        delta=(f"{money(abs(over), 0)} {'over' if over > 0 else 'under'}"
               if budget > 0 else None),
        delta_color="inverse" if over > 0 else "normal",
        delta_arrow="up" if over > 0 else "down",
        delta_description="vs budget" if budget > 0 else None,
        chart_data=mtd_curve, chart_type="area", border=True,
        help="Month-to-date spend plus the last-7-day run rate for the "
             "remaining days of the month.",
    )
with k4:
    st.metric(
        "Anomalies detected", f"{len(spikes_cur)}",
        delta=f"{p1_count} critical" if p1_count else "none critical",
        delta_color="inverse" if p1_count else "off",
        delta_arrow="off",
        delta_description=f"{money(excess_cur, 0)} above baseline",
        chart_data=spike_counts, chart_type="bar", border=True,
    )

st.markdown('<div style="height:.5rem"></div>', unsafe_allow_html=True)
tab_overview, tab_anomalies, tab_services, tab_savings = st.tabs(
    ["Overview", f"Anomalies ({len(spikes_cur)})", "Services", "Savings"]
)


# ── Overview ──────────────────────────────────────────────────
with tab_overview:
    left, right = st.columns([2.1, 1], gap="medium")

    with left:
        with st.container(border=True, key="card-1"):
            st.markdown(
                '<div class="cc-h">Daily spend</div>'
                '<div class="cc-sub">Total for selected services, with 7-day average. '
                'Markers show days with a flagged spike.</div>',
                unsafe_allow_html=True,
            )
            ma7 = daily_total.rolling(7, min_periods=1).mean()
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=cur_total.index, y=cur_total.values, mode="lines",
                name="Daily", line=dict(color=ACCENT, width=2),
                fill="tozeroy", fillcolor="rgba(51,140,237,0.10)",
                hovertemplate="%{x|%a %b %d}<br><b>$%{y:,.2f}</b><extra>Daily</extra>",
            ))
            fig.add_trace(go.Scatter(
                x=ma7[ma7.index >= start].index, y=ma7[ma7.index >= start].values,
                mode="lines", name="7-day avg", line=dict(color=MUTED, width=1.5),
                hovertemplate="$%{y:,.2f}<extra>7-day avg</extra>",
            ))
            if not spikes_cur.empty:
                rank = {"P1": 0, "P2": 1, "P3": 2}
                by_day = (
                    spikes_cur.assign(r=spikes_cur["severity"].map(rank))
                    .sort_values("r")
                    .groupby("date")
                    .agg(severity=("severity", "first"),
                         services=("service", lambda s: ", ".join(short_name(x) for x in s)))
                )
                fig.add_trace(go.Scatter(
                    x=by_day.index, y=cur_total.reindex(by_day.index).values,
                    mode="markers", name="Spike",
                    marker=dict(size=11, color=[SEVERITY[s]["color"] for s in by_day["severity"]],
                                line=dict(color=SURFACE, width=2)),
                    customdata=list(zip(by_day["severity"], by_day["services"])),
                    hovertemplate="<b>%{customdata[0]} spike</b> · %{customdata[1]}<extra></extra>",
                ))
            fig.update_layout(**base_layout(300, hovermode="x unified"))
            st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

        with st.container(border=True, key="card-2"):
            st.markdown(
                '<div class="cc-h">Weekly spend by service</div>'
                '<div class="cc-sub">Complete weeks only — the current partial week is excluded.</div>',
                unsafe_allow_html=True,
            )
            wk = weekly_all[(weekly_all["service"].isin(selected))
                            & (weekly_all["week_start"] >= start - pd.Timedelta(days=6))]
            fig_w = go.Figure()
            for svc in [s for s in services_ranked if s in selected]:
                d = wk[wk["service"] == svc]
                fig_w.add_trace(go.Bar(
                    x=d["week_start"], y=d["weekly_cost"], name=short_name(svc),
                    marker=dict(color=SERVICE_COLOR[svc], line=dict(color=SURFACE, width=1)),
                    hovertemplate=f"{short_name(svc)}: $%{{y:,.2f}}<extra></extra>",
                ))
            fig_w.update_layout(**base_layout(
                300, barmode="stack", bargap=0.35, barcornerradius=4,
                hovermode="x unified", showlegend=True,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, traceorder="normal",
                            font=dict(color=MUTED, size=11), title=None),
                margin=dict(l=0, r=8, t=30, b=0),
            ))
            fig_w.update_xaxes(tickformat="%b %d")
            st.plotly_chart(fig_w, width="stretch", config=PLOT_CONFIG)

    with right:
        # Budget
        with st.container(border=True, key="card-3"):
            used = mtd / budget if budget else 0
            proj = forecast / budget if budget else 0
            if budget <= 0:
                status = ("No budget set", MUTED)
            elif forecast > budget:
                status = (f"▲ At risk · projected {money(forecast - budget, 0)} over", SEVERITY["P1"]["color"])
            elif forecast > budget * 0.9:
                status = ("● Close to budget", SEVERITY["P3"]["color"])
            else:
                status = ("✓ On track", DOWN_GOOD)
            bar_color = SEVERITY["P1"]["color"] if forecast > budget > 0 else ACCENT
            st.markdown(f"""
<div class="cc-h">{anchor:%B} budget</div>
<div class="cc-sub">Selected services, month to date</div>
<div><span class="cc-big">{money(mtd, 0)}</span><span class="cc-of">of {money(budget, 0)}</span></div>
<div class="cc-bar">
  <span style="width:{min(proj, 1) * 100:.1f}%;background:{bar_color};opacity:.3"></span>
  <span style="width:{min(used, 1) * 100:.1f}%;background:{bar_color}"></span>
</div>
<div class="cc-bar-legend"><span>{used:.0%} used</span><span>{proj:.0%} projected</span></div>
<span class="cc-status" style="color:{status[1]}">{status[0]}</span>
<div style="height:.9rem"></div>
<div class="cc-kv"><span>Run rate (7-day avg)</span><span>{money(run_rate)}/day</span></div>
<div class="cc-kv"><span>Days remaining</span><span>{remaining_days}</span></div>
<div class="cc-kv"><span>Projected month-end</span><span>{money(forecast, 0)}</span></div>
""", unsafe_allow_html=True)

        # Biggest movers
        with st.container(border=True, key="card-4"):
            w_now = daily_sel[daily_sel["date"] > anchor - pd.Timedelta(days=7)]
            w_before = daily_sel[(daily_sel["date"] > anchor - pd.Timedelta(days=14))
                                 & (daily_sel["date"] <= anchor - pd.Timedelta(days=7))]
            movers = pd.DataFrame({
                "now": w_now.groupby("service")["cost_usd"].sum(),
                "before": w_before.groupby("service")["cost_usd"].sum(),
            }).fillna(0)
            movers["abs"] = movers["now"] - movers["before"]
            movers["pct"] = movers["abs"] / movers["before"].where(movers["before"] > 0)
            movers = movers.reindex(movers["abs"].abs().sort_values(ascending=False).index).head(5)

            rows = ""
            for svc, r in movers.iterrows():
                up = r["abs"] > 0
                color = UP_BAD if up else DOWN_GOOD
                arrow = "▲" if up else "▼"
                pct = f"{arrow} {abs(r['pct']):.1%}" if pd.notna(r["pct"]) else "new"
                rows += (f'<div class="cc-mover"><span class="name">{short_name(svc)}</span>'
                         f'<span class="abs">{"+" if up else "−"}{money(abs(r["abs"]))}</span>'
                         f'<span class="pct" style="color:{color}">{pct}</span></div>')
            st.markdown(
                '<div class="cc-h">Biggest movers</div>'
                '<div class="cc-sub">Last 7 days vs the 7 days before</div>' + rows,
                unsafe_allow_html=True,
            )


# ── Anomalies ─────────────────────────────────────────────────
with tab_anomalies:
    if spikes_cur.empty:
        st.success(f"No spikes above z = {threshold:.2f} in the last {period_days} days.")
    else:
        table = spikes_cur.sort_values(["daily_zscore"], ascending=False).reset_index(drop=True)
        show = pd.DataFrame({
            "Severity": [f"{s} · {SEVERITY[s]['label']}" for s in table["severity"]],
            "Date": table["date"].dt.date,
            "Service": table["service"].map(short_name),
            "Actual": table["cost_usd"],
            "Expected": table["rolling_mean"],
            "Excess": table["excess_usd"],
            "Z-score": table["daily_zscore"],
        })

        t_left, t_right = st.columns([1.15, 1], gap="medium")
        with t_left:
            with st.container(border=True, key="card-5"):
                st.markdown(
                    '<div class="cc-h">Flagged days</div>'
                    '<div class="cc-sub">Select a row to see it against its baseline.</div>',
                    unsafe_allow_html=True,
                )
                event = st.dataframe(
                    show, hide_index=True, width="stretch",
                    on_select="rerun", selection_mode="single-row", key="anomaly_table",
                    column_config={
                        "Actual": st.column_config.NumberColumn(format="$%.2f"),
                        "Expected": st.column_config.NumberColumn(format="$%.2f"),
                        "Excess": st.column_config.NumberColumn(format="+$%.2f"),
                        "Z-score": st.column_config.ProgressColumn(
                            format="%.1f", min_value=0,
                            max_value=float(max(6.0, table["daily_zscore"].max()))),
                    },
                )
                st.download_button(
                    "Export anomalies (CSV)",
                    table.drop(columns=["summary"]).to_csv(index=False).encode(),
                    file_name=f"anomalies_{start:%Y%m%d}_{anchor:%Y%m%d}.csv",
                    mime="text/csv",
                )

        rows_sel = event.selection.rows if event and event.selection else []
        pick = table.iloc[rows_sel[0] if rows_sel else 0]

        with t_right:
            with st.container(border=True, key="card-6"):
                sev = SEVERITY[pick["severity"]]
                st.markdown(
                    f'<div class="cc-h">{pick["service"]} · {pick["date"]:%b %d, %Y}</div>'
                    f'<div class="cc-sub"><span class="cc-pill" style="color:{sev["color"]}">'
                    f'{pick["severity"]} {sev["label"]}</span>&nbsp; '
                    f'{pick["cost_usd"] / pick["rolling_mean"] - 1:+.0%} vs expected</div>',
                    unsafe_allow_html=True,
                )
                lo = pick["date"] - pd.Timedelta(days=21)
                hi = pick["date"] + pd.Timedelta(days=10)
                svc_d = daily_all[(daily_all["service"] == pick["service"])
                                  & (daily_all["date"] >= lo) & (daily_all["date"] <= hi)]
                band_hi = svc_d["rolling_mean"] + threshold * svc_d["rolling_std"]
                band_lo = (svc_d["rolling_mean"] - threshold * svc_d["rolling_std"]).clip(lower=0)

                fig_i = go.Figure()
                fig_i.add_trace(go.Scatter(x=svc_d["date"], y=band_lo, mode="lines",
                                           line=dict(width=0), hoverinfo="skip"))
                fig_i.add_trace(go.Scatter(
                    x=svc_d["date"], y=band_hi, mode="lines", line=dict(width=0),
                    fill="tonexty", fillcolor="rgba(156,156,156,0.14)",
                    name="Expected range",
                    hovertemplate="Upper bound $%{y:,.2f}<extra></extra>",
                ))
                fig_i.add_trace(go.Scatter(
                    x=svc_d["date"], y=svc_d["rolling_mean"], mode="lines",
                    line=dict(color=MUTED, width=1.5), name="Baseline",
                    hovertemplate="Baseline $%{y:,.2f}<extra></extra>",
                ))
                fig_i.add_trace(go.Scatter(
                    x=svc_d["date"], y=svc_d["cost_usd"], mode="lines",
                    line=dict(color=SERVICE_COLOR[pick["service"]], width=2), name="Actual",
                    hovertemplate="Actual $%{y:,.2f}<extra></extra>",
                ))
                fig_i.add_trace(go.Scatter(
                    x=[pick["date"]], y=[pick["cost_usd"]], mode="markers",
                    marker=dict(size=13, color=sev["color"], line=dict(color=SURFACE, width=2)),
                    hoverinfo="skip",
                ))
                fig_i.update_layout(**base_layout(250, hovermode="x unified"))
                fig_i.update_xaxes(tickformat="%b %d")
                st.plotly_chart(fig_i, width="stretch", config=PLOT_CONFIG)

                action = PLAYBOOK.get(pick["service"], ("Review recent changes.", 0, 0))[0]
                st.markdown(f"""
<div class="cc-kv"><span>Actual cost</span><span>{money(pick['cost_usd'])}</span></div>
<div class="cc-kv"><span>Expected (14-day baseline)</span><span>{money(pick['rolling_mean'])}</span></div>
<div class="cc-kv"><span>Excess</span><span>+{money(pick['excess_usd'])}</span></div>
<div class="cc-kv"><span>Z-score</span><span>{pick['daily_zscore']:.2f}</span></div>
<div class="cc-sub" style="margin-top:.8rem"><b style="color:{TEXT}">Where to look:</b> {action}</div>
""", unsafe_allow_html=True)


# ── Services ──────────────────────────────────────────────────
with tab_services:
    with st.container(border=True, key="card-7"):
        st.markdown(
            f'<div class="cc-h">Service breakdown</div>'
            f'<div class="cc-sub">Last {period_days} days. Change compares the last 7 days with the 7 before.</div>',
            unsafe_allow_html=True,
        )
        by_svc = cur.groupby("service")["cost_usd"].sum()
        rows = []
        for svc in [s for s in services_ranked if s in selected]:
            s_daily = cur[cur["service"] == svc].sort_values("date")
            now7 = daily_sel[(daily_sel["service"] == svc)
                             & (daily_sel["date"] > anchor - pd.Timedelta(days=7))]["cost_usd"].sum()
            before7 = daily_sel[(daily_sel["service"] == svc)
                                & (daily_sel["date"] > anchor - pd.Timedelta(days=14))
                                & (daily_sel["date"] <= anchor - pd.Timedelta(days=7))]["cost_usd"].sum()
            rows.append({
                "Service": svc,
                "Spend": by_svc.get(svc, 0.0),
                "Share": by_svc.get(svc, 0.0) / spend if spend else 0,
                "Avg / day": by_svc.get(svc, 0.0) / period_days,
                "7d change": (now7 - before7) / before7 if before7 else None,
                "Spikes": int((spikes_cur["service"] == svc).sum()),
                "Trend": s_daily["cost_usd"].round(2).tolist(),
            })
        svc_table = pd.DataFrame(rows).sort_values("Spend", ascending=False)
        st.dataframe(
            svc_table, hide_index=True, width="stretch",
            column_config={
                "Spend": st.column_config.NumberColumn(format="$%.2f"),
                "Share": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                "Avg / day": st.column_config.NumberColumn(format="$%.2f"),
                "7d change": st.column_config.NumberColumn(format="percent"),
                "Trend": st.column_config.AreaChartColumn(f"Daily · {period_days}d", y_min=0),
            },
        )
        export = cur.loc[:, ["date", "service", "cost_usd"]].sort_values(["date", "service"])
        st.download_button(
            "Export daily costs (CSV)", export.to_csv(index=False).encode(),
            file_name=f"daily_costs_{start:%Y%m%d}_{anchor:%Y%m%d}.csv", mime="text/csv",
        )


# ── Savings ───────────────────────────────────────────────────
with tab_savings:
    recs = [s for s in services_ranked if s in selected and s in PLAYBOOK]
    last30 = daily_sel[daily_sel["date"] > anchor - pd.Timedelta(days=30)]
    monthly = last30.groupby("service")["cost_usd"].sum()
    lo_total = sum(monthly.get(s, 0) * PLAYBOOK[s][1] for s in recs)
    hi_total = sum(monthly.get(s, 0) * PLAYBOOK[s][2] for s in recs)

    s1, s2, s3 = st.columns(3)
    s1.metric("Potential monthly savings",
              f"\\{money(lo_total, 0)} – \\{money(hi_total, 0)}",
              border=True, help="Typical reduction ranges applied to each service's "
                                "last-30-day spend.")
    s2.metric("Share of monthly spend",
              f"{lo_total / monthly.sum():.0%}–{hi_total / monthly.sum():.0%}"
              if monthly.sum() else "—", border=True)
    s3.metric(f"Spike overspend · {period_days}d", money(excess_cur), border=True,
              help="Cost above baseline on flagged days — recoverable with faster response.")

    cols = st.columns(3, gap="medium")
    for i, svc in enumerate(recs):
        tip, lo, hi = PLAYBOOK[svc]
        m = monthly.get(svc, 0.0)
        with cols[i % 3]:
            with st.container(border=True, key=f"card-rec-{i}-8"):
                st.markdown(f"""
<div class="cc-rec-head">
  <span class="cc-rec-name">{short_name(svc)}</span>
  <span class="cc-rec-spend">{money(m)} / month</span>
</div>
<div class="cc-rec-tip">{tip}</div>
<div class="cc-rec-save">Save {money(m * lo, 0)}–{money(m * hi, 0)} / month · {lo:.0%}–{hi:.0%}</div>
""", unsafe_allow_html=True)


st.markdown(
    '<div class="cc-footer">CloudCostBot · Python · Pandas · AWS Lambda · Terraform · Streamlit</div>',
    unsafe_allow_html=True,
)
