"""Branded welcome experience for CampusPlacementAI."""
from __future__ import annotations

import html
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]


def _inline_logo_svg() -> str:
    logo_path = ROOT / "assets" / "campusplacementai_logo.svg"
    if not logo_path.exists():
        return ""
    return logo_path.read_text(encoding="utf-8").strip()


def render_landing_page(dashboard_page) -> None:
    """Render an explanatory welcome page and route into the live dashboard."""
    logo_svg = _inline_logo_svg()
    st.html(f"""
    <style>
      .cpa-welcome,.cpa-section,.cpa-features-grid,.cpa-steps-grid,.cpa-footer {{
        --ink:#10233f; --muted:#54657b; --teal:#0f766e; --line:#dce6ee;
      }}
      .cpa-nav {{
        display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:1rem;
        padding:.75rem 1.1rem; border:1px solid var(--line); border-radius:16px;
        background:rgba(255,255,255,.92); box-shadow:0 8px 28px rgba(16,35,63,.05);
      }}
      .cpa-brand-wrap {{ display:flex; align-items:center; gap:.75rem; }}
      .cpa-brand-icon {{ width:38px; height:38px; flex:0 0 38px; display:grid; place-items:center; }}
      .cpa-brand-icon svg {{ width:38px; height:38px; display:block; border-radius:10px; }}
      .cpa-brand {{ color:var(--ink); font-size:1.08rem; font-weight:750; letter-spacing:-.02em; line-height:1.2; }}
      .cpa-brand small {{ display:block; color:var(--muted); font-size:.75rem; font-weight:500; letter-spacing:0; margin-top:.1rem; }}
      .cpa-nav-note {{
        color:var(--teal); background:#e6f4f1; border:1px solid #c5e8e1;
        padding:.32rem .75rem; border-radius:999px; font-size:.8rem; font-weight:600;
      }}
      .st-key-cpa_landing_hero {{
        position:relative; overflow:hidden; margin-top:1.15rem; padding:clamp(1.5rem,3.8vw,3.1rem);
        border-radius:26px; color:#f8fbff;
        background:linear-gradient(122deg,#0d1728 0%,#142b49 68%,#0e5e65 140%);
        box-shadow:0 22px 55px rgba(13,23,40,.17);
      }}
      .st-key-cpa_landing_hero:after {{
        content:""; position:absolute; width:22rem; height:22rem; right:-8rem; top:-12rem; pointer-events:none;
        border-radius:50%; border:1px solid rgba(125,211,252,.22);
        box-shadow:0 0 0 32px rgba(125,211,252,.035),0 0 0 66px rgba(125,211,252,.025);
      }}
      .cpa-copy {{ position:relative; z-index:1; animation:cpa-in .65s ease-out both; }}
      .cpa-eyebrow {{
        color:#8be0d5; text-transform:uppercase; letter-spacing:.13em; font-size:.76rem; font-weight:700;
      }}
      .st-key-cpa_landing_hero h1, .cpa-copy h1 {{
        margin:.7rem 0 .65rem; color:#ffffff; font-size:clamp(2.05rem,3.9vw,3.35rem);
        font-weight:800; line-height:1.08; letter-spacing:-.035em;
      }}
      .cpa-tagline {{ color:#c3f3ec; font-size:clamp(1.02rem,1.55vw,1.25rem); font-weight:600; margin-bottom:.7rem; }}
      .cpa-description {{ max-width:39rem; color:#d6e3f0; font-size:1rem; line-height:1.72; margin:0; }}
      .st-key-cpa_landing_illustration img {{
        position:relative; z-index:1; width:100%; max-width:520px; animation:cpa-float 7s ease-in-out infinite;
      }}
      .cpa-discover-wrap {{ display:flex; align-items:center; width:100%; }}
      a.cpa-discover-btn {{
        display:inline-flex; align-items:center; justify-content:center; gap:.45rem;
        width:100%; min-height:2.55rem; padding:.45rem 1rem; border-radius:8px;
        border:1px solid #cbd5e1; background:#ffffff; color:#10233f; font-size:.94rem; font-weight:600;
        text-decoration:none; transition:border-color .18s ease,background-color .18s ease,transform .18s ease;
      }}
      a.cpa-discover-btn:hover {{ border-color:#0f766e; background:#f0fdfa; color:#0f766e; transform:translateY(-1px); }}
      a.cpa-discover-btn:focus-visible {{ outline:2px solid #0f766e; outline-offset:2px; }}
      .cpa-section {{ margin-top:2.4rem; margin-bottom:1rem; scroll-margin-top:1.5rem; }}
      .cpa-section h2 {{ color:var(--ink); font-size:1.65rem; font-weight:750; letter-spacing:-.03em; margin:0 0 .35rem; }}
      .cpa-section p {{ color:var(--muted); line-height:1.65; margin:0; }}
      .cpa-features-grid {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:1rem; }}
      .cpa-card {{
        display:flex; flex-direction:column; padding:1.2rem 1.25rem; border:1px solid var(--line); border-radius:18px;
        background:#fff; transition:transform .2s ease,box-shadow .2s ease,border-color .2s ease;
      }}
      .cpa-card:hover {{ transform:translateY(-3px); border-color:#9bd9ce; box-shadow:0 14px 30px rgba(16,35,63,.09); }}
      .cpa-card-badge {{
        display:inline-block; align-self:flex-start; font-size:.72rem; font-weight:700; text-transform:uppercase;
        letter-spacing:.06em; color:var(--teal); background:#e6f4f1; padding:.18rem .55rem; border-radius:999px; margin-bottom:.55rem;
      }}
      .cpa-card strong {{ display:block; margin:0 0 .4rem; color:var(--ink); font-size:1.02rem; }}
      .cpa-card span {{ color:var(--muted); font-size:.91rem; line-height:1.55; }}
      .cpa-steps-grid {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:.9rem; }}
      .cpa-step {{
        display:flex; gap:.85rem; align-items:flex-start; padding:1.05rem; border-radius:16px;
        background:#fff; border:1px solid var(--line);
      }}
      .cpa-step b {{
        display:grid; place-items:center; flex:0 0 2rem; height:2rem; border-radius:50%;
        color:#fff; background:var(--teal); font-size:.82rem;
      }}
      .cpa-step strong {{ color:var(--ink); font-size:.96rem; }}
      .cpa-step span {{ color:var(--muted); font-size:.88rem; line-height:1.5; display:block; margin-top:.2rem; }}
      .cpa-footer {{
        margin-top:2.4rem; padding:1.2rem 0 .4rem; border-top:1px solid var(--line);
        color:var(--muted); font-size:.85rem; line-height:1.6;
      }}
      @keyframes cpa-in {{ from {{opacity:0; transform:translateY(14px)}} to {{opacity:1; transform:translateY(0)}} }}
      @keyframes cpa-float {{ 0%,100% {{transform:translateY(0)}} 50% {{transform:translateY(-7px)}} }}
      @media(max-width:1024px) {{
        .cpa-features-grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
        .cpa-steps-grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
      }}
      @media(max-width:800px) {{
        .st-key-cpa_landing_hero {{ padding:1.25rem; border-radius:20px; }}
        .st-key-cpa_landing_illustration img {{ max-width:420px; }}
      }}
      @media(max-width:640px) {{
        .cpa-features-grid, .cpa-steps-grid {{ grid-template-columns:1fr; }}
      }}
      @media(prefers-reduced-motion:reduce) {{
        *,*::before,*::after {{
          animation-duration:.01ms!important; animation-iteration-count:1!important;
          scroll-behavior:auto!important; transition-duration:.01ms!important;
        }}
      }}
    </style>
    <div class="cpa-welcome">
      <div class="cpa-nav">
        <div class="cpa-brand-wrap">
          <div class="cpa-brand-icon" aria-hidden="true">{logo_svg}</div>
          <div class="cpa-brand">CampusPlacementAI<small>Campus Placement Analytics, Prediction and Agentic AI System</small></div>
        </div>
        <span class="cpa-nav-note">Career decisions, informed by data</span>
      </div>
    </div>
    """)

    with st.container(key="cpa_landing_hero"):
        copy, illustration = st.columns([1.1, .9], vertical_alignment="center", gap="large")
        with copy:
            st.html("""<div class="cpa-copy"><div class="cpa-eyebrow">Campus placement intelligence</div>
              <h1>Welcome to<br>CampusPlacementAI</h1>
              <div class="cpa-tagline">Transforming Student Data into Smarter Career Decisions.</div>
              <p class="cpa-description">Explore a connected workspace for placement analytics, student outcomes, evaluated predictions and AI-assisted analysis. Start with the Executive Overview, then move through the tools using the grouped navigation.</p>
            </div>""")
        with illustration:
            with st.container(key="cpa_landing_illustration"):
                st.image(
                    str(ROOT / "assets" / "campusplacementai_hero.svg"),
                    alt="Students stand before a campus building beside a placement outcome chart.",
                    width="stretch",
                )

    action, discover = st.columns([1, 1], vertical_alignment="center", gap="small")
    with action:
        if st.button(
            "Explore Dashboard",
            type="primary",
            icon=":material/arrow_forward:",
            key="welcome_explore_dashboard",
            width="stretch",
        ):
            st.switch_page(dashboard_page)
    with discover:
        st.html(
            '<div class="cpa-discover-wrap"><a class="cpa-discover-btn" href="#cpa-features">Discover features ↓</a></div>'
        )

    st.html("""<div id="cpa-features" class="cpa-section"><h2>One workspace, connected decisions</h2>
      <p>Use the navigation to move from trusted inputs to analysis, predictions and documented outputs.</p></div>""")
    cards = [
        ("Ingestion", "Data you can inspect", "Upload and map datasets, review quality checks, versions, import lineage and validation reports."),
        ("Analytics", "Analytics that answer questions", "Explore placement, branch, college-tier and skill outcomes with filters and reusable dashboards."),
        ("Machine Learning", "Evaluated predictions", "Compare model results, inspect metrics and feature signals, then make individual or batch estimates."),
        ("Agentic AI", "AI with visible tools", "Use the Hugging Face assistant when credentials are configured, or inspect agent tool plans and execution history."),
        ("Reporting", "Reports ready to share", "Export analytics and model evaluations in supported CSV, Excel and PDF formats."),
        ("SQL & Health", "SQL and operations", "Inspect the local schema, run validated read-only queries and check database and service configuration."),
    ]
    cards_html = "".join(
        f'<div class="cpa-card"><span class="cpa-card-badge">{html.escape(badge)}</span>'
        f"<strong>{html.escape(title)}</strong><span>{html.escape(description)}</span></div>"
        for badge, title, description in cards
    )
    st.html(f'<div class="cpa-features-grid">{cards_html}</div>')

    st.html("""<div class="cpa-section"><h2>How it works</h2><p>The workflow keeps the path from source data to decision visible.</p></div>""")
    steps = [
        ("01", "Validate", "Import data and inspect schema, quality and validation findings."),
        ("02", "Explore", "Filter database-backed summaries and build views for the question at hand."),
        ("03", "Evaluate", "Train and compare models against available records before generating estimates."),
        ("04", "Act and report", "Use explicit AI tools where configured, review execution history and export results."),
    ]
    steps_html = "".join(
        f'<div class="cpa-step"><b>{html.escape(number)}</b><div><strong>{html.escape(title)}</strong>'
        f"<span>{html.escape(body)}</span></div></div>"
        for number, title, body in steps
    )
    st.html(f'<div class="cpa-steps-grid">{steps_html}</div>')

    st.html("""<div class="cpa-footer">CampusPlacementAI · Campus Placement Analytics, Prediction and Agentic AI System<br>
      Local project workspace. Data and external service availability depend on the configured database and credentials. No login or secure identity is implied.</div>""")
