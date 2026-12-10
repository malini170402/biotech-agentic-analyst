from __future__ import annotations

import html
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Biotech Agentic Analyst",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

import insights as ins
import theme
from mistral_ocr_pipeline.pipeline import (
    run_science_pipeline,
    parse_pipeline_results,
)
from flow.science_flow import ScienceFlow
from flow.state import ScienceFlowState
from models import ExtractedFigure
from utils import decode_thumbnail

theme.inject()

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------


def _reset_analysis_metrics(*, increment_uploader: bool = False) -> None:
    st.session_state.flow_state = None
    st.session_state.page_count = 0
    st.session_state.quality_score = None
    st.session_state.pipeline_steps = []
    st.session_state.chat_history = []
    if increment_uploader:
        st.session_state.uploader_key += 1


for _key, _default in [
    ("flow_state", None),
    ("page_count", 0),
    ("quality_score", None),
    ("pipeline_steps", []),
    ("uploader_key", 0),
    ("chat_history", []),
    ("source_name", ""),
]:
    if _key not in st.session_state:
        st.session_state[_key] = _default


# ---------------------------------------------------------------------------
# Mistral client, cached across reruns
# ---------------------------------------------------------------------------


@st.cache_resource
def init_mistral_client():
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        return None, "MISTRAL_API_KEY is not set. Add it to your .env file."
    try:
        from mistralai.client import Mistral

        return Mistral(api_key=api_key), True
    except Exception as exc:
        return None, str(exc)


# ---------------------------------------------------------------------------
# PDF preview, cached by file content
# ---------------------------------------------------------------------------


@st.cache_data(show_spinner=False)
def _render_pdf_pages(pdf_bytes: bytes) -> list[bytes]:
    import fitz

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    mat = fitz.Matrix(2.0, 2.0)
    pages = [doc[i].get_pixmap(matrix=mat).tobytes("png") for i in range(len(doc))]
    doc.close()
    return pages


def _render_pdf_preview(pdf_bytes: bytes) -> None:
    try:
        pages = _render_pdf_pages(pdf_bytes)
        for i, page_png in enumerate(pages):
            st.image(page_png, caption=f"Page {i + 1} of {len(pages)}", width="stretch")
    except Exception:
        st.caption("PDF preview unavailable")


# ---------------------------------------------------------------------------
# Tab 1: Figure intelligence (with search and filters)
# ---------------------------------------------------------------------------


def _thumb(extracted: ExtractedFigure | None):
    if extracted and extracted.thumbnail_b64:
        return decode_thumbnail(extracted.thumbnail_b64)
    return None


def _tab_figure_intelligence(state: ScienceFlowState, records: list[ins.Record]) -> None:
    discarded = len(state.figure_intelligences) - len(records)
    if discarded:
        theme.note(
            f"Showing {len(records)} of {len(state.figure_intelligences)} figures. "
            f"{discarded} were discarded because they are not data charts or failed the "
            "image and caption check. See the Extraction gallery for details."
        )

    all_types = sorted({t for r in records for t in r.chart_types})
    all_tags = sorted({t.strip().lower() for r in records for t in r.fi.knowledge_base_tags if t.strip()})

    c_search, c_type, c_tag = st.columns([2, 1, 1])
    query = c_search.text_input("Search", placeholder="Search findings, keywords, variables…")
    types_sel = c_type.multiselect("Chart type", all_types)
    tags_sel = c_tag.multiselect("Keyword", all_tags)

    shown = [
        r
        for r in records
        if ins.matches(r, query)
        and (not types_sel or set(types_sel) & set(r.chart_types))
        and (not tags_sel or set(tags_sel) & {t.strip().lower() for t in r.fi.knowledge_base_tags})
    ]
    if len(shown) != len(records):
        theme.note(f"{len(shown)} of {len(records)} figures match your filters.")
    if not shown:
        st.info("No figures match these filters. Clear a filter to see more.")
        return

    for idx, r in enumerate(shown):
        with st.expander(f"{r.label} · {r.title}", expanded=(idx == 0)):
            head_l, head_r = st.columns([6, 1])
            head_l.markdown(f'<div class="fig-title">{html.escape(r.title)}</div>', unsafe_allow_html=True)
            head_r.markdown(
                f'<div style="text-align:right">{theme.chip(f"p. {r.page}" if r.page else "p. ?", "page")}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(theme.chips(r.chart_types[:3], "type"), unsafe_allow_html=True)
            st.markdown(theme.finding(r.fi.key_finding), unsafe_allow_html=True)

            col_img, col_meta = st.columns([1, 2])
            with col_img:
                img = _thumb(r.ex)
                if img:
                    st.image(img, width="stretch")
                else:
                    st.caption("No preview")

            with col_meta:
                axes = []
                if r.ex and r.ex.x_axis:
                    axes.append(theme.axis_chip("x", r.ex.x_axis))
                if r.ex and r.ex.y_axis:
                    axes.append(theme.axis_chip("y", r.ex.y_axis))
                out = ""
                if axes:
                    out += theme.field("Axes", "".join(axes))
                if r.fi.variables_compared:
                    out += theme.field("Groups and variables", theme.chips(r.fi.variables_compared[:4], "tag"))
                if r.fi.quantitative_highlights:
                    out += theme.field(
                        "Quantitative highlights", theme.chips(r.fi.quantitative_highlights[:4], "number")
                    )
                if r.fi.knowledge_base_tags:
                    out += theme.field("Keywords", theme.chips(r.fi.knowledge_base_tags, "tag"))
                out += theme.field("Significance", f"<div>{html.escape(r.fi.biological_significance)}</div>")
                st.markdown(out, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Tab 2: Extraction gallery (extended feature 1)
# ---------------------------------------------------------------------------


def _tab_extraction_gallery(state: ScienceFlowState) -> None:
    by_fi = {fi.figure_id: fi for fi in state.figure_intelligences}
    counts = ins.audit_counts(state)
    summary = " ".join(
        theme.chip(f"{n} {label.lower()}", kind)
        for label, kind in [("Kept", "ok"), ("Not a data chart", "warn"), ("Failed sanity check", "bad"), ("Not analyzed", "warn")]
        if (n := counts.get(label, 0))
    )
    st.markdown(
        f'<div class="muted" style="margin-bottom:.4rem">Every figure Mistral OCR 4 found, '
        f"including the ones the analyst agent discarded.</div>{summary}",
        unsafe_allow_html=True,
    )

    f1, f2 = st.columns([2, 1])
    status_pick = f1.segmented_control(
        "Status", ["All", "Kept", "Discarded"], default="All", label_visibility="collapsed"
    ) or "All"
    pages = sorted({f.page_number for f in state.figures})
    page_pick = f2.selectbox("Page", ["All pages", *pages], label_visibility="collapsed")

    items = []
    for f in state.figures:
        label, kind, reason = ins.figure_status(by_fi.get(f.figure_id))
        if status_pick == "Kept" and label != "Kept":
            continue
        if status_pick == "Discarded" and label == "Kept":
            continue
        if page_pick != "All pages" and f.page_number != page_pick:
            continue
        items.append((f, label, kind, reason))

    if not items:
        st.info("No figures match this view. Switch the status or page filter.")
        return

    for row_start in range(0, len(items), 3):
        cols = st.columns(3)
        for col, (f, label, kind, reason) in zip(cols, items[row_start : row_start + 3]):
            with col, st.container(border=True):
                img = _thumb(f)
                if img:
                    st.image(img, width="stretch")
                st.markdown(
                    f'<div class="fig-title" style="font-size:1.05rem">{html.escape(f.title or f.figure_id)}</div>'
                    f'{theme.chip(f"p. {f.page_number}", "page")}{theme.chip(f.chart_type, "type")}'
                    f"{theme.chip(label, kind)}",
                    unsafe_allow_html=True,
                )
                if reason:
                    st.markdown(f'<div class="muted">{html.escape(reason)}</div>', unsafe_allow_html=True)
                with st.expander("Caption and conditions"):
                    st.markdown(html.escape(f.caption) or "No caption extracted.")
                    if f.data_summary:
                        st.markdown(theme.field("OCR data summary", html.escape(f.data_summary)), unsafe_allow_html=True)
                    if f.conditions:
                        st.markdown(theme.field("Conditions", theme.chips(f.conditions, "tag")), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Tab 3: Cross-figure insights (extended feature 2)
# ---------------------------------------------------------------------------


def _tab_insights(records: list[ins.Record]) -> None:
    left, right = st.columns(2)
    with left:
        st.markdown("#### Chart types")
        st.bar_chart(ins.chart_type_counts(records), color="#0F5C63", horizontal=True)
    with right:
        st.markdown("#### Most common keywords")
        kw = ins.keyword_counts(records)
        if kw.empty:
            st.caption("No keywords were generated.")
        else:
            st.bar_chart(kw, color="#0F5C63", horizontal=True)

    st.markdown("#### Keywords shared across figures")
    shared = ins.shared_keywords(records)
    if shared:
        rows = "".join(
            f'<div style="margin:.3rem 0">{theme.chip(k, "tag")}'
            f'<span class="muted">{html.escape(", ".join(v))}</span></div>'
            for k, v in list(shared.items())[:15]
        )
        st.markdown(rows, unsafe_allow_html=True)
    else:
        st.caption("No keyword appears in more than one figure.")

    st.markdown("#### Key numbers")
    hl = ins.highlights_dataframe(records)
    if hl.empty:
        st.caption("No quantitative highlights were found.")
    else:
        st.dataframe(hl, hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# Tab 4: Ask the paper and export (extended feature 2)
# ---------------------------------------------------------------------------


def _tab_ask_and_export(records: list[ins.Record], client) -> None:
    st.markdown("#### Ask about these figures")
    theme.note("Answers use only the figure intelligence above, and cite figures like (Fig. 2).")

    pending = None
    cols = st.columns(len(ins.SUGGESTED_QUESTIONS))
    for col, q in zip(cols, ins.SUGGESTED_QUESTIONS):
        if col.button(q, key=f"sugg_{q}", width="stretch"):
            pending = q

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    question = st.chat_input("Ask a question about this paper…", disabled=client is None) or pending
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Reading the figures…"):
                try:
                    answer = ins.ask_paper(client, question, records, st.session_state.chat_history)
                except Exception as exc:
                    answer = f"The question could not be answered: {exc}"
            st.markdown(answer)
        st.session_state.chat_history += [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]

    st.markdown("#### Export")
    stem = Path(st.session_state.source_name or "figures").stem
    e1, e2, e3 = st.columns(3)
    e1.download_button(
        "Markdown report",
        ins.build_markdown_report(records, st.session_state.source_name or "uploaded PDF"),
        file_name=f"{stem}_report.md",
        mime="text/markdown",
        width="stretch",
    )
    e2.download_button(
        "CSV table",
        ins.records_dataframe(records).to_csv(index=False),
        file_name=f"{stem}_figures.csv",
        mime="text/csv",
        width="stretch",
    )
    e3.download_button(
        "JSON data",
        ins.build_json(records),
        file_name=f"{stem}_figures.json",
        mime="application/json",
        width="stretch",
    )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    theme.side_title("Source paper")

    uploaded_file = st.file_uploader(
        "Upload a scientific PDF",
        type=["pdf"],
        key=f"pdf_uploader_{st.session_state.uploader_key}",
    )

    if uploaded_file is not None:
        st.caption(uploaded_file.name)
        with st.container(height=420, border=True):
            _render_pdf_preview(bytes(uploaded_file.getbuffer()))

    client, client_err = init_mistral_client()
    if client is not None:
        theme.status_line("Mistral connected. Ready to analyze.")
    else:
        theme.status_line(f"Pipeline unavailable. {client_err}", ok=False)

    analyze_button = st.button(
        "Run analysis",
        disabled=(uploaded_file is None or client is None),
        type="primary",
        width="stretch",
    )


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

col_header, col_clear = st.columns([9, 1])
with col_header:
    theme.app_header()
with col_clear:
    if st.button("Clear", width="stretch"):
        _reset_analysis_metrics(increment_uploader=True)
        st.rerun()
st.markdown("")


# ---------------------------------------------------------------------------
# Analysis execution (pipeline logic unchanged)
# ---------------------------------------------------------------------------

if analyze_button and uploaded_file is not None and client is not None:
    _reset_analysis_metrics()
    st.session_state.source_name = uploaded_file.name

    tmp_path: str | None = None
    pipeline_results: dict | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
            tmp_file.write(uploaded_file.getbuffer())
            tmp_path = tmp_file.name

        with st.status("Extracting figures…", expanded=True) as status_pipeline:
            st.write("Uploading the PDF and running Mistral OCR 4 with Document AI extraction.")
            try:
                from mistralai.client.errors import SDKError

                pipeline_results = run_science_pipeline(client, tmp_path)
                figures, page_count, quality_score = parse_pipeline_results(pipeline_results)
                st.session_state.page_count = page_count
                st.session_state.quality_score = quality_score
                st.write(f"Found {len(figures)} figures across {page_count} pages.")
                status_pipeline.update(label="Figures extracted", state="complete", expanded=False)
                st.session_state.pipeline_steps = []
            except SDKError as exc:
                status_pipeline.update(label="Mistral OCR request failed", state="error")
                st.error(f"Mistral OCR error: {exc}")
                st.stop()
            except RuntimeError as exc:
                status_pipeline.update(label="Result parsing failed", state="error")
                st.error(str(exc))
                if pipeline_results is not None:
                    raw = getattr(pipeline_results.get("ocr"), "document_annotation", None)
                    if raw is not None:
                        with st.expander("Raw document_annotation (for debugging)"):
                            st.code(str(raw)[:4000], language="json")
                st.stop()

        if not figures:
            st.warning(
                "No figures were extracted. The PDF may not contain charts, or the "
                "extraction quality was too low. Try a different paper."
            )
            if pipeline_results is not None:
                raw = getattr(pipeline_results.get("ocr"), "document_annotation", None)
                if raw is not None:
                    with st.expander("Debug: raw document_annotation"):
                        st.code(str(raw)[:4000], language="json")
            st.stop()

        with st.status("Interpreting figures…", expanded=True) as status_analyst:
            st.write(f"The analyst agent is reading {len(figures)} figures.")
            flow = ScienceFlow()
            flow.state.figures = figures
            flow.state.file_path = tmp_path

            try:
                flow.kickoff()
            except Exception as exc:
                status_analyst.update(label="Figure analysis failed", state="error")
                st.error(f"Figure analyst agent error: {exc}")
                st.stop()

            if flow.state.quality == "poor":
                status_analyst.update(label="Figure analysis skipped. No usable figures.", state="error")
                st.warning(flow.state.error or "No usable figures detected.")
            else:
                n = len(flow.state.figure_intelligences)
                q = st.session_state.quality_score
                q_str = f", average page confidence {round(q * 100)}%" if q is not None else ""
                label = f"{n} figures interpreted{q_str}"
                st.write(label)
                if flow.state.error:
                    status_analyst.update(label=f"{label} (some failed)", state="complete", expanded=True)
                    st.warning(flow.state.error)
                else:
                    status_analyst.update(label=label, state="complete", expanded=False)
                st.session_state.pipeline_steps.append(label)

        st.session_state.flow_state = flow.state
        st.rerun()

    except Exception as exc:
        st.error(f"Unexpected error: {exc}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

if st.session_state.flow_state is not None and uploaded_file is not None:
    state: ScienceFlowState = st.session_state.flow_state
    records = ins.kept_records(state)

    for step in st.session_state.pipeline_steps:
        theme.trail_step(step)

    q = st.session_state.quality_score
    theme.stat_strip(
        [
            (str(st.session_state.page_count), "Pages read"),
            (str(len(state.figures)), "Figures found"),
            (str(len(records)), "Data charts kept"),
            (f"{round(q * 100)}%" if q is not None else "n/a", "Average OCR confidence"),
        ]
    )

    if not state.figure_intelligences:
        st.info("No figure intelligence is available for this paper.")
    else:
        tab_fi, tab_gallery, tab_insights, tab_ask = st.tabs(
            ["Figure intelligence", "Extraction gallery", "Cross-figure insights", "Ask and export"]
        )
        with tab_fi:
            if records:
                _tab_figure_intelligence(state, records)
            else:
                st.info("No figures passed the chart-type and sanity checks. See the Extraction gallery.")
        with tab_gallery:
            _tab_extraction_gallery(state)
        with tab_insights:
            if records:
                _tab_insights(records)
            else:
                st.info("Insights need at least one data chart that passed the checks.")
        with tab_ask:
            if records:
                _tab_ask_and_export(records, client)
            else:
                st.info("Ask and export need at least one data chart that passed the checks.")
else:
    theme.empty_state(uploaded_file.name if uploaded_file is not None else None)