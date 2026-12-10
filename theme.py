"""Single source of truth for the app's look and feel.

Every screen (sidebar, header, empty state, results tabs, chat) pulls its
styling from here, so the whole app stays uniform.

Design tokens
-------------
bench   #F4F7F7  page background (cool lab-bench grey)
paper   #FFFFFF  cards and sidebar
ink     #14262B  text
slate   #5B6F74  secondary text
teal    #0F5C63  primary actions, chart-type chips
stain   #A3195B  histology-stain magenta, used ONLY for key findings
"""

from __future__ import annotations

import html

import streamlit as st

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap');

:root {
  --bench: #F4F7F7;
  --paper: #FFFFFF;
  --ink: #14262B;
  --slate: #5B6F74;
  --line: #D9E2E3;
  --teal: #0F5C63;
  --teal-tint: #E1F0F0;
  --stain: #A3195B;
  --stain-tint: #F9E4EE;
  --neutral-tint: #E9EFF0;
  --ok: #1F6B45;      --ok-tint: #E3F2E9;
  --warn: #7A4B00;    --warn-tint: #FBEFD5;
  --bad: #8F1D2C;     --bad-tint: #FBE5E8;
  --serif: 'Source Serif 4', Georgia, serif;
  --sans: 'IBM Plex Sans', system-ui, sans-serif;
}

/* ---- base ---------------------------------------------------------- */
.stApp { background: var(--bench); font-family: var(--sans); color: var(--ink); }
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1180px; padding-top: 2.2rem; padding-bottom: 4rem; }
h1, h2, h3, h4 { font-family: var(--serif); color: var(--ink); letter-spacing: -0.01em; }
p, li, label, .stCaption { line-height: 1.55; }

/* ---- sidebar ------------------------------------------------------- */
[data-testid="stSidebar"] { background: var(--paper); border-right: 1px solid var(--line); }
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }
.side-title { font-family: var(--serif); font-size: 1.35rem; font-weight: 600; margin: 0 0 .75rem; }

/* ---- buttons ------------------------------------------------------- */
[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondary"],
[data-testid="stDownloadButton"] button {
  border-radius: 8px; font-family: var(--sans); font-weight: 500;
  transition: background .15s, border-color .15s;
}
[data-testid="stBaseButton-secondary"],
[data-testid="stDownloadButton"] button { background: var(--paper); border: 1px solid var(--line); color: var(--ink); }
[data-testid="stBaseButton-secondary"]:hover,
[data-testid="stDownloadButton"] button:hover { border-color: var(--teal); color: var(--teal); }

/* ---- upload -------------------------------------------------------- */
[data-testid="stFileUploaderDropzone"] {
  background: var(--teal-tint); border: 1.5px dashed var(--teal); border-radius: 10px;
}

/* ---- tabs ---------------------------------------------------------- */
button[data-baseweb="tab"] { font-family: var(--sans); font-weight: 500; color: var(--slate); }
button[data-baseweb="tab"][aria-selected="true"] { color: var(--teal); }
[data-baseweb="tab-list"] { gap: 1.25rem; border-bottom: 1px solid var(--line); }

/* ---- bordered containers, expanders, status, chat ------------------ */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius: 10px; }
[data-testid="stExpander"] details,
[data-testid="stStatus"] details {
  background: var(--paper); border: 1px solid var(--line); border-radius: 10px;
}
[data-testid="stExpander"] summary { font-weight: 500; }
[data-testid="stChatMessage"] {
  background: var(--paper); border: 1px solid var(--line); border-radius: 10px; padding: .9rem 1rem;
}
[data-testid="stAlert"] { border-radius: 8px; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }

/* ---- header -------------------------------------------------------- */
.app-title { font-family: var(--serif); font-size: 2.1rem; font-weight: 600; line-height: 1.15; margin: 0; }
.app-sub { color: var(--slate); font-size: 1.02rem; margin: .35rem 0 .6rem; max-width: 60ch; }
.powered { display: flex; align-items: center; gap: .6rem; color: var(--slate); font-size: .85rem; }
.powered img { height: 18px; width: auto; }

/* ---- chips (one shape, five meanings) ------------------------------ */
.chip {
  display: inline-block; margin: 2px 4px 2px 0; padding: 2px 9px; border-radius: 6px;
  font-size: .8rem; font-weight: 500; line-height: 1.5;
}
.chip.type    { background: var(--teal-tint);    color: var(--teal); }
.chip.tag     { background: var(--neutral-tint); color: var(--ink); }
.chip.number  { background: var(--paper); color: var(--ink); border: 1px solid var(--line); }
.chip.page    { background: var(--paper); color: var(--slate); border: 1px solid var(--line); }
.chip.ok      { background: var(--ok-tint);   color: var(--ok); }
.chip.warn    { background: var(--warn-tint); color: var(--warn); }
.chip.bad     { background: var(--bad-tint);  color: var(--bad); }
.axis { display: inline-flex; margin: 2px 4px 2px 0; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; font-size: .8rem; }
.axis b { background: var(--ink); color: var(--paper); padding: 2px 7px; font-weight: 600; }
.axis span { padding: 2px 9px; background: var(--paper); }

/* ---- content blocks ------------------------------------------------ */
.field-label { color: var(--slate); font-size: .82rem; font-weight: 600; margin: .8rem 0 .2rem; }
.fig-title { font-family: var(--serif); font-size: 1.2rem; font-weight: 600; margin: 0 0 .3rem; }
.finding {
  border-left: 3px solid var(--stain); background: var(--stain-tint);
  padding: .65rem .9rem; border-radius: 0 8px 8px 0; margin: .4rem 0 1rem; font-weight: 500;
}
.muted { color: var(--slate); font-size: .88rem; }
.note  { color: var(--slate); font-size: .88rem; margin: .25rem 0 1rem; }

/* ---- stat strip ---------------------------------------------------- */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .75rem; margin: .5rem 0 1.4rem; }
.stat { background: var(--paper); border: 1px solid var(--line); border-radius: 10px; padding: .8rem 1rem; }
.stat .v { font-family: var(--serif); font-size: 1.7rem; font-weight: 600; line-height: 1.1; }
.stat .l { color: var(--slate); font-size: .84rem; margin-top: .15rem; }

/* ---- progress trail + sidebar status ------------------------------- */
.trail { display: flex; align-items: center; gap: .5rem; color: var(--slate); font-size: .9rem; margin-bottom: .25rem; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); display: inline-block; }
.dot.bad { background: var(--bad); }
.status-line { display: flex; align-items: center; gap: .5rem; font-size: .88rem; margin: .8rem 0; }

/* ---- empty state --------------------------------------------------- */
.empty { background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 1.8rem 2rem; }
.empty h3 { margin: 0 0 .3rem; font-size: 1.5rem; }
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1rem; margin-top: 1.2rem; }
.step { border-top: 2px solid var(--teal); padding-top: .6rem; }
.step b { display: block; margin-bottom: .15rem; }
.step span { color: var(--slate); font-size: .9rem; }
</style>
"""


def inject() -> None:
    """Inject the shared stylesheet. Call once, right after set_page_config."""
    st.markdown(_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------


def chip(text: str, kind: str = "tag") -> str:
    """kind: type | tag | number | page | ok | warn | bad"""
    return f'<span class="chip {kind}">{html.escape(str(text))}</span>'


def chips(items: list[str], kind: str = "tag") -> str:
    return "".join(chip(i, kind) for i in items)


def axis_chip(label: str, value: str) -> str:
    return f'<span class="axis"><b>{html.escape(label)}</b><span>{html.escape(value)}</span></span>'


def field(label: str, inner_html: str) -> str:
    return f'<div class="field-label">{html.escape(label)}</div>{inner_html}'


def finding(text: str) -> str:
    return f'<div class="finding">{html.escape(text)}</div>'


def note(text: str) -> None:
    st.markdown(f'<div class="note">{html.escape(text)}</div>', unsafe_allow_html=True)


def status_line(text: str, ok: bool = True) -> None:
    cls = "dot" if ok else "dot bad"
    st.markdown(
        f'<div class="status-line"><span class="{cls}"></span>{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def trail_step(text: str) -> None:
    st.markdown(
        f'<div class="trail"><span class="dot"></span>{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def stat_strip(items: list[tuple[str, str]]) -> None:
    """items: (value, label) pairs."""
    cells = "".join(
        f'<div class="stat"><div class="v">{html.escape(v)}</div>'
        f'<div class="l">{html.escape(l)}</div></div>'
        for v, l in items
    )
    st.markdown(f'<div class="stats">{cells}</div>', unsafe_allow_html=True)


def side_title(text: str) -> None:
    st.markdown(f'<div class="side-title">{html.escape(text)}</div>', unsafe_allow_html=True)


def app_header() -> None:
    st.markdown(
        '<div class="app-title">Biotech Agentic Analyst</div>'
        '<div class="app-sub">Turn the figures in a scientific paper into structured, '
        "searchable findings.</div>"
        '<div class="powered">Powered by '
        '<img src="https://cdn.prod.website-files.com/66cf2bfc3ed15b02da0ca770/66d07240057721394308addd_Logo%20(1).svg">'
        " and "
        '<img src="https://docs.mistral.ai/assets/logos/vibe.svg"></div>',
        unsafe_allow_html=True,
    )


def empty_state(file_name: str | None) -> None:
    if file_name:
        title = "Ready to analyze"
        body = (
            f"<b>{html.escape(file_name)}</b> is loaded. "
            "Choose Run analysis in the sidebar to extract and interpret its figures."
        )
    else:
        title = "Start with a paper"
        body = "Upload a scientific PDF in the sidebar to extract and interpret its figures."
    st.markdown(
        f'<div class="empty"><h3>{title}</h3><div class="muted">{body}</div>'
        '<div class="steps">'
        '<div class="step"><b>1. Upload</b><span>Add a PDF. A page preview appears in the sidebar.</span></div>'
        '<div class="step"><b>2. Run analysis</b><span>Mistral OCR 4 finds every figure, then the analyst agent interprets each chart.</span></div>'
        '<div class="step"><b>3. Explore</b><span>Filter findings, audit what was extracted, compare figures, ask questions and export.</span></div>'
        "</div></div>",
        unsafe_allow_html=True,
    )