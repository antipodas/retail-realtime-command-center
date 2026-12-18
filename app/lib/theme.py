"""Premium design system for the Retail Command Center, Nimbus Group editorial look.

Inspired by the Nimbus / Nimbus Group visual language: radical minimalism, a monochrome
palette (near-black ink on bone-white paper), a high-contrast fashion-magazine
serif for display type, hairline rules, and generous whitespace. No decorative
colour, data uses a graphite ramp; only reserved status colours (muted, editorial)
signal state. The result reads like a fashion house's internal report, not a BI tool.

Palette provenance: the graphite data ramp + muted status colours were chosen for
≥3:1 contrast on the bone-white surface; status colours are reserved (never a series).
"""
from __future__ import annotations

# --- Corporate palette (Nimbus / Nimbus Group spec) --------------------------------
# Primarily black & white; greys and stone beige are secondary only.
BLACK = "#000000"
WHITE = "#FFFFFF"
ANTHRACITE = "#262626"   # secondary text
GREY_MID = "#767676"     # muted text
GREY_LINE = "#D9D9D9"    # lines / dividers
OFF_WHITE = "#F5F4F2"    # alternate backgrounds
STONE_BEIGE = "#D5CEC4"  # optional neutral accent

# --- Surfaces ---------------------------------------------------------------
SURFACE_0 = OFF_WHITE    # page, off-white
SURFACE_1 = WHITE        # card surface, clean white
SURFACE_2 = OFF_WHITE    # raised / hover
BORDER = GREY_LINE       # hairline dividers
BORDER_STRONG = BLACK
INK = BLACK               # primary ink
TEXT_PRIMARY = BLACK
TEXT_SECONDARY = ANTHRACITE
TEXT_MUTED = GREY_MID

# Accent is black itself (monochrome). Stone beige is the only optional neutral.
ACCENT = BLACK
ACCENT_DEEP = BLACK
STONE = STONE_BEIGE

# Data ramp: black → mid-grey scale, fixed order. Monochrome by design, 
# identity comes from order + direct labels, not hue.
SERIES = [BLACK, "#3a3a3a", GREY_MID, "#a6a6a6", GREY_LINE,
          ANTHRACITE, "#565656", "#8f8f8f"]

# Reserved status palette, restrained, editorial (state, never a series).
STATUS = {
    "good": "#3f6b52",       # deep muted green
    "warning": "#8a6d1f",    # muted ochre
    "serious": "#9c4a1c",    # burnt sienna
    "critical": "#7d2626",   # oxblood
    "info": ANTHRACITE,
}

# Brand code -> display name + a stable graphite tone (colour follows entity).
# Code → (Nimbus Group brand display name, stable graphite tone). Codes are the keys
# stored in the gold tables; names are the real Nimbus Group group brands.
BRANDS = {
    "AURORA": ("Nimbus", SERIES[0]),
    "MAISON": ("Maison Duo", SERIES[1]),
    "PULSE": ("Northline", SERIES[2]),
    "TERRA": ("Bloc", SERIES[3]),
    "LUME": ("Strada", SERIES[5]),
    "ORIGIN": ("Oasi", SERIES[6]),
}

# High-contrast fashion serif for display; clean grotesque for body.
SERIF = ("'Playfair Display', 'Times New Roman', Georgia, serif")
FONT_STACK = ("'Inter', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', "
              "Arial, sans-serif")


def css() -> str:
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700;800;900&family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"], .stApp {{ font-family: {FONT_STACK}; }}
.stApp {{
    background: {SURFACE_0};
    color: {TEXT_PRIMARY};
}}
#MainMenu, footer {{ visibility: hidden; }}
/* Hide the header bar's contents but NOT the sidebar expand control, otherwise
   once the sidebar is collapsed there's no way to reopen it. */
header[data-testid="stHeader"] {{ background: transparent; }}
header[data-testid="stHeader"] > * {{ visibility: hidden; }}
/* Keep the "expand sidebar" arrow visible + clickable in every Streamlit variant. */
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"],
[data-testid="stExpandSidebarButton"],
button[kind="header"],
[data-testid="stSidebarCollapsedControl"] * {{
    visibility: visible !important; opacity: 1 !important; display: flex !important;
    color: {INK} !important; z-index: 999 !important;
}}
[data-testid="stSidebarCollapsedControl"] svg,
[data-testid="stExpandSidebarButton"] svg {{ fill: {INK} !important; color: {INK} !important; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3.5rem; max-width: 1480px; }}

/* Sidebar, stark white, hairline divider */
section[data-testid="stSidebar"] {{
    background: {SURFACE_1};
    border-right: 1px solid {BORDER_STRONG};
}}
section[data-testid="stSidebar"] * {{ color: {TEXT_PRIMARY}; }}
section[data-testid="stSidebar"] .rt-muted {{ color: {TEXT_MUTED}; }}

/* Premium nav (st.navigation), show ALL links from the start, no "Show more".
   Streamlit caps the nav list height and adds a collapse toggle; force every
   plausible container to full height + visible overflow, and hide the toggle. */
section[data-testid="stSidebar"] [data-testid="stSidebarNav"],
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] > div,
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] ul,
section[data-testid="stSidebar"] nav,
section[data-testid="stSidebar"] nav ul {{
    max-height: none !important;
    overflow: visible !important;
    -webkit-mask-image: none !important;
    mask-image: none !important;
}}
/* Hide the "Show more / Show less" collapse control in every known variant. */
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"],
section[data-testid="stSidebar"] [data-testid="stSidebarNavViewButton"],
section[data-testid="stSidebar"] [data-testid="stNavSectionMoreButton"],
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] button {{
    display: none !important;
}}
/* Nav section header (e.g. COMMAND CENTER) */
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] > div:first-child {{
    text-transform: uppercase; letter-spacing: 0.22em; font-size: 0.62rem;
    color: {TEXT_MUTED}; font-weight: 600;
}}
/* Nav links */
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {{
    border-radius: 0 !important; padding: 8px 12px !important;
    border-left: 2px solid transparent; margin: 1px 0;
}}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a span {{
    font-size: 0.9rem !important; font-weight: 500 !important; letter-spacing: 0.01em;
    color: {TEXT_SECONDARY} !important;
}}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {{
    background: {OFF_WHITE} !important;
}}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover span {{
    color: {INK} !important;
}}
/* Active nav link, black left rule + ink text */
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {{
    background: {OFF_WHITE} !important; border-left: 2px solid {INK};
}}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] span {{
    color: {INK} !important; font-weight: 700 !important;
}}
/* Hide the auto "Show more" toggle if it ever appears */
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {{ display: none; }}

/* Typography, display serif, tight tracking */
h1, h2, h3 {{ color: {INK}; font-family: {SERIF}; letter-spacing: -0.01em; font-weight: 700; }}
h1 {{ font-size: 2.3rem; }}
h2 {{ font-size: 1.6rem; }}
h3, .stMarkdown h5 {{ font-family: {FONT_STACK}; font-weight: 600; letter-spacing: 0.02em; }}
.stMarkdown h5 {{ text-transform: uppercase; font-size: 0.82rem; letter-spacing: 0.14em;
    color: {TEXT_SECONDARY}; border-bottom: 1px solid {BORDER}; padding-bottom: 6px; }}
.rt-eyebrow {{
    text-transform: uppercase; letter-spacing: 0.34em; font-size: 0.66rem;
    color: {TEXT_MUTED}; font-weight: 600;
}}
.rt-subtle {{ color: {TEXT_SECONDARY}; font-size: 0.92rem; }}
.rt-muted {{ color: {TEXT_MUTED}; font-size: 0.78rem; letter-spacing: 0.02em; }}

/* Hero, editorial masthead: black rule top+bottom, serif title */
.rt-hero {{
    display:flex; align-items:flex-end; justify-content:space-between;
    padding: 26px 4px 20px; margin-bottom: 22px;
    background: transparent;
    border-top: 2px solid {INK};
    border-bottom: 1px solid {INK};
}}
.rt-hero .title {{ font-family: {SERIF}; font-size: 2.35rem; font-weight: 800;
    color: {INK}; line-height: 1.02; letter-spacing: -0.015em; }}
.rt-hero .sub {{ color: {TEXT_SECONDARY}; font-size: 0.92rem; margin-top: 8px; max-width: 720px; }}
.rt-badge {{
    display:inline-flex; align-items:center; gap:9px; padding: 7px 14px;
    border-radius: 0; font-size: 0.66rem; font-weight:600; letter-spacing: 0.16em;
    text-transform: uppercase;
    background: {INK}; color: #fff; border: 1px solid {INK};
}}
.rt-dot {{ width:7px; height:7px; border-radius:50%; background:{STONE};
    box-shadow: 0 0 0 0 rgba(138,129,114,0.7); animation: rtpulse 2.2s infinite; }}
@keyframes rtpulse {{
  0% {{ box-shadow: 0 0 0 0 rgba(138,129,114,0.6); }}
  70% {{ box-shadow: 0 0 0 9px rgba(138,129,114,0); }}
  100% {{ box-shadow: 0 0 0 0 rgba(138,129,114,0); }}
}}

/* KPI cards, flat, hairline, no shadow; the number is the hero (serif) */
.rt-kpi {{
    background: {SURFACE_1}; border: 1px solid {BORDER_STRONG}; border-radius: 0;
    padding: 20px 22px; height: 100%;
    transition: background .15s ease;
}}
.rt-kpi:hover {{ background: {SURFACE_2}; }}
.rt-kpi .label {{ color: {TEXT_MUTED}; font-size: 0.68rem; text-transform: uppercase;
    letter-spacing: 0.18em; font-weight: 600; }}
.rt-kpi .value {{ font-family: {SERIF}; font-size: 2.1rem; font-weight: 800; color: {INK};
    margin-top: 8px; line-height: 1.0; }}
.rt-kpi .delta {{ font-size: 0.78rem; font-weight: 500; margin-top: 8px;
    letter-spacing: 0.02em; }}
.rt-up {{ color: {STATUS['good']}; }}
.rt-down {{ color: {STATUS['critical']}; }}
.rt-flat {{ color: {TEXT_MUTED}; }}

/* Generic panel */
.rt-panel {{
    background: {SURFACE_1}; border: 1px solid {BORDER}; border-radius: 0;
    padding: 20px 22px; margin-bottom: 8px;
}}

/* Alert / anomaly cards, hairline left rule, no fills */
.rt-alert {{
    border-radius: 0; padding: 14px 18px; margin-bottom: 10px;
    background: {SURFACE_1}; border: 1px solid {BORDER};
    border-left: 3px solid {TEXT_MUTED};
}}
.rt-alert.critical {{ border-left-color: {STATUS['critical']}; }}
.rt-alert.serious  {{ border-left-color: {STATUS['serious']}; }}
.rt-alert.warning  {{ border-left-color: {STATUS['warning']}; }}
.rt-alert.good     {{ border-left-color: {STATUS['good']}; }}
.rt-alert .head {{ display:flex; align-items:center; justify-content:space-between; gap: 10px; }}
.rt-alert .t {{ font-weight: 600; color: {INK}; font-size: 0.98rem; letter-spacing: 0.01em; }}
.rt-alert .body {{ color: {TEXT_SECONDARY}; font-size: 0.85rem; margin-top: 5px; line-height: 1.45; }}
.rt-chip {{
    display:inline-block; padding: 3px 9px; border-radius: 0; font-size: 0.62rem;
    font-weight: 600; letter-spacing: 0.14em; text-transform: uppercase;
    border: 1px solid currentColor;
}}

/* Recommended action, inverted block (black card, white type): the couture moment */
.rt-action {{
    background: {INK}; color: #fff;
    border: none; border-radius: 0; padding: 22px 24px; margin-top: 6px;
}}
.rt-action .k {{ color: {STONE}; font-weight:600; font-size:0.66rem; text-transform:uppercase;
    letter-spacing: 0.28em; }}
.rt-action .rt-subtle {{ color: #cfc9bf; }}

/* Buttons, sharp, monochrome, uppercase */
.stButton>button {{
    border-radius: 0; border: 1px solid {INK}; background: {SURFACE_1};
    color: {INK}; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase;
    font-size: 0.76rem;
}}
.stButton>button:hover {{ background: {INK}; color: #fff; border-color: {INK}; }}
.stButton>button[kind="primary"] {{ background: {INK}; color: #fff; }}
.stButton>button[kind="primary"]:hover {{ background: {ACCENT_DEEP}; }}

div[data-testid="stMetric"] {{ background:{SURFACE_1}; border:1px solid {BORDER_STRONG};
    border-radius: 0; padding: 16px; }}

/* Dataframes, flat, bordered */
.stDataFrame {{ border: 1px solid {BORDER_STRONG}; border-radius: 0; }}

/* Selectbox / slider accents to black */
div[data-baseweb="select"] > div {{ border-radius: 0 !important; border-color: {BORDER_STRONG} !important; }}
.stSlider [data-baseweb="slider"] div[role="slider"] {{ background: {INK} !important; }}

/* Warehouse selector, make it obviously clickable (affordance). Filled dark
   'select' look with a caret + hover, so users know they can switch engines. */
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
    background: {INK} !important;
    border: 1px solid {INK} !important;
    cursor: pointer !important;
    box-shadow: 0 2px 0 0 rgba(0,0,0,0.25);
    transition: background .12s ease, box-shadow .12s ease;
}}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div * {{
    color: {WHITE} !important; font-weight: 600 !important;
}}
section[data-testid="stSidebar"] div[data-baseweb="select"] svg {{ fill: {WHITE} !important; }}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div:hover {{
    background: {ANTHRACITE} !important; box-shadow: 0 3px 0 0 {STONE_BEIGE};
}}
/* "click to compare" hint chip under the selector */
.rt-switch-hint {{
    display:inline-flex; align-items:center; gap:6px; margin-top:6px;
    font-size:0.7rem; font-weight:600; letter-spacing:0.04em; color:{ANTHRACITE};
}}
.rt-switch-hint::before {{ content:'▾'; font-size:0.9rem; color:{INK}; }}

.rt-copilot-answer {{
    background: {SURFACE_1}; border: 1px solid {BORDER}; border-left: 3px solid {INK};
    border-radius: 0; padding: 16px 18px; color: {INK}; font-size: 0.96rem; line-height: 1.5;
}}
.rt-tag {{ font-family:{SERIF}; font-style: italic; color:{TEXT_SECONDARY}; }}
</style>
"""


# Large editorial fashion photography for the masthead (monochrome, grayscaled
# via CSS so it always reads black-and-white regardless of source). Static image
# URLs, no paid service.
EDITORIAL_IMAGES = [
    "https://images.unsplash.com/photo-1445205170230-053b83016050?auto=format&fit=crop&w=1600&q=80",
    "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=1600&q=80",
]


def editorial_banner(kicker: str, headline: str, image: str | None = None) -> str:
    """A large black-and-white fashion-editorial cover band."""
    img = image or EDITORIAL_IMAGES[0]
    return f"""
<div style="position:relative; width:100%; height:280px; overflow:hidden;
     border-top:2px solid {BLACK}; border-bottom:2px solid {BLACK}; margin-bottom:22px;
     background:{BLACK};">
  <img src="{img}" style="width:100%; height:100%; object-fit:cover;
       filter:grayscale(100%) contrast(1.05); opacity:0.86;" alt="editorial"/>
  <div style="position:absolute; inset:0; display:flex; flex-direction:column;
       justify-content:flex-end; padding:26px 30px;
       background:linear-gradient(180deg, rgba(0,0,0,0) 30%, rgba(0,0,0,0.55) 100%);">
    <div style="text-transform:uppercase; letter-spacing:0.34em; font-size:0.66rem;
         color:{OFF_WHITE}; font-weight:600;">{kicker}</div>
    <div style="font-family:{SERIF}; font-size:2.9rem; font-weight:800; color:{WHITE};
         line-height:1.0; letter-spacing:-0.015em; margin-top:6px; max-width:900px;">{headline}</div>
  </div>
</div>
"""


# --- HTML component builders -------------------------------------------------
def hero(title: str, subtitle: str, status_text: str) -> str:
    return f"""
<div class="rt-hero">
  <div>
    <div class="rt-eyebrow">Nimbus Group &middot; Real-Time Lakehouse</div>
    <div class="title">{title}</div>
    <div class="sub">{subtitle}</div>
  </div>
  <div style="text-align:right; padding-bottom: 6px;">
    <span class="rt-badge"><span class="rt-dot"></span>{status_text}</span>
  </div>
</div>
"""


def kpi(label: str, value: str, delta: str | None = None, direction: str = "flat") -> str:
    d = ""
    if delta is not None:
        arrow = "↑" if direction == "up" else ("↓" if direction == "down" else ", ")
        d = f'<div class="delta rt-{direction}">{arrow} {delta}</div>'
    return f'<div class="rt-kpi"><div class="label">{label}</div>' \
           f'<div class="value">{value}</div>{d}</div>'


def alert(severity: str, title: str, body: str, chip: str | None = None) -> str:
    color = STATUS.get(severity, TEXT_MUTED)
    chip_html = (f'<span class="rt-chip" style="color:{color};">{chip}</span>') if chip else ""
    return f"""
<div class="rt-alert {severity}">
  <div class="head"><span class="t">{title}</span>{chip_html}</div>
  <div class="body">{body}</div>
</div>
"""


def action(title: str, body: str) -> str:
    return f'<div class="rt-action"><div class="k">Recommended action</div>' \
           f'<div style="font-family:{SERIF};font-weight:700;font-size:1.15rem;margin:8px 0 6px;color:#fff;">{title}</div>' \
           f'<div class="rt-subtle">{body}</div></div>'


def brand_name(code: str) -> str:
    return BRANDS.get(code, (code, SERIES[0]))[0]


def brand_color(code: str) -> str:
    return BRANDS.get(code, (code, SERIES[0]))[1]


def architecture_diagram() -> str:
    """A clean HTML/CSS flow diagram of the read path, two lanes (PREP on
    standard DBSQL, SERVING on Real-Time Lakehouse) with boxed stages + arrows.
    Replaces the old ASCII <pre> block."""
    def box(title, sub, filled=False):
        bg = INK if filled else SURFACE_1
        fg = WHITE if filled else INK
        subc = STONE_BEIGE if filled else TEXT_MUTED
        return (
            f"<div style='flex:1;min-width:120px;border:1px solid {INK};"
            f"background:{bg};padding:12px 14px;text-align:center'>"
            f"<div style='font-weight:700;font-size:0.86rem;color:{fg}'>{title}</div>"
            f"<div style='font-size:0.68rem;color:{subc};margin-top:3px'>{sub}</div></div>")

    arrow = (f"<div style='display:flex;align-items:center;justify-content:center;"
             f"color:{TEXT_MUTED};font-size:1.2rem;padding:0 4px'>→</div>")

    def lane(label, tone, items):
        boxes = arrow.join(items)
        return (
            f"<div style='margin-bottom:14px'>"
            f"<div style='display:inline-block;background:{tone};color:{WHITE};"
            f"font-size:0.62rem;font-weight:700;letter-spacing:0.14em;text-transform:uppercase;"
            f"padding:3px 10px;margin-bottom:6px'>{label}</div>"
            f"<div style='display:flex;align-items:stretch;gap:0'>{boxes}</div></div>")

    prep = lane("Prep · standard serverless DBSQL", ANTHRACITE, [
        box("Synthetic generator", "NumPy · 9 datasets"),
        box("UC Volume", "raw Parquet landing"),
        box("Bronze tables", "read_files() CTAS"),
        box("Gold serving (g_*)", "pre-joined · OPTIMIZE · liquid clustering", filled=True),
    ])
    serve = lane("Serving · Real-Time Warehouse (Small)", "#c0392b", [
        box("Gold serving (g_*)", "governed UC tables", filled=True),
        box("SDK Statement Exec API", "RT-compatible reads"),
        box("Streamlit app", "12 pages · no caching"),
        box("AI copilot", "Foundation Model API"),
    ])
    return (
        f"<div class='rt-panel' style='padding:18px 20px'>{prep}"
        f"<div style='text-align:center;color:{TEXT_MUTED};font-size:0.7rem;"
        f"letter-spacing:0.1em;margin:2px 0 12px'>▼ &nbsp; the app reads ONLY the gold "
        f"tables, live, on the selected engine &nbsp; ▼</div>{serve}</div>")


def plotly_layout(fig, height: int = 320, legend: bool = True):
    """Apply the Nimbus Group editorial layout to a Plotly figure. One axis only,
    hairline gridlines, monochrome ink, serif-free tick labels."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=28, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT_SECONDARY, size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                    bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_PRIMARY)) if legend else dict(),
        showlegend=legend,
        hoverlabel=dict(bgcolor=INK, font_size=12, font_family="Inter", font_color="#fff"),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, color=TEXT_MUTED, linecolor=INK,
                     linewidth=1)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(17,17,17,0.06)",
                     zeroline=False, color=TEXT_MUTED)
    return fig
