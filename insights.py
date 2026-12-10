"""Analysis helpers built on top of the existing pipeline output.

Nothing here touches the OCR pipeline or the CrewAI flow: it only reads
`state.figures` (ExtractedFigure) and `state.figure_intelligences`
(FigureIntelligence) and derives new views from them.
"""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from models import ExtractedFigure, FigureIntelligence


@dataclass
class Record:
    """One analysed figure with a stable display number (Fig. 1, Fig. 2, ...)."""

    n: int
    fi: FigureIntelligence
    ex: Optional[ExtractedFigure]

    @property
    def label(self) -> str:
        return f"Fig. {self.n}"

    @property
    def page(self) -> Optional[int]:
        return self.ex.page_number if self.ex else None

    @property
    def title(self) -> str:
        return self.ex.title if (self.ex and self.ex.title) else self.fi.figure_id

    @property
    def chart_types(self) -> list[str]:
        return split_types(self.fi.chart_type)


def split_types(value: str) -> list[str]:
    return [t.strip().capitalize() for t in value.split(",") if t.strip()]


def lookup(state) -> dict[str, ExtractedFigure]:
    return {f.figure_id: f for f in state.figures}


def kept_records(state) -> list[Record]:
    """Figures that are real data charts and passed the sanity check."""
    ex_by_id = lookup(state)
    kept = [
        fi
        for fi in state.figure_intelligences
        if fi.is_quantitative_chart and fi.passes_sanity_check
    ]
    return [Record(i + 1, fi, ex_by_id.get(fi.figure_id)) for i, fi in enumerate(kept)]


# ---------------------------------------------------------------------------
# Feature 1 (extended): extraction audit
# ---------------------------------------------------------------------------


def figure_status(fi: Optional[FigureIntelligence]) -> tuple[str, str, str]:
    """Return (label, chip kind, reason) describing what happened to a figure."""
    if fi is None:
        return "Not analyzed", "warn", "The analyst agent returned nothing for this figure."
    if not fi.is_quantitative_chart:
        return "Not a data chart", "warn", fi.rejection_reason or "Not a plotted chart of data."
    if not fi.passes_sanity_check:
        return "Failed sanity check", "bad", fi.rejection_reason or "Image and caption do not match."
    return "Kept", "ok", ""


def audit_counts(state) -> dict[str, int]:
    by_fi = {fi.figure_id: fi for fi in state.figure_intelligences}
    counts: Counter[str] = Counter()
    for f in state.figures:
        counts[figure_status(by_fi.get(f.figure_id))[0]] += 1
    return dict(counts)


# ---------------------------------------------------------------------------
# Feature 2 (extended): cross-figure insights
# ---------------------------------------------------------------------------


def records_dataframe(records: list[Record]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Figure": r.label,
                "Page": r.page,
                "Title": r.title,
                "Chart type": ", ".join(r.chart_types),
                "Key finding": r.fi.key_finding,
                "Variables compared": "; ".join(r.fi.variables_compared),
                "Quantitative highlights": "; ".join(r.fi.quantitative_highlights),
                "Keywords": "; ".join(r.fi.knowledge_base_tags),
                "Significance": r.fi.biological_significance,
            }
            for r in records
        ]
    )


def chart_type_counts(records: list[Record]) -> pd.Series:
    c = Counter(t for r in records for t in r.chart_types)
    return pd.Series(c, dtype="int64").sort_values(ascending=False)


def keyword_counts(records: list[Record], top: int = 12) -> pd.Series:
    c = Counter(t.strip().lower() for r in records for t in r.fi.knowledge_base_tags if t.strip())
    return pd.Series(dict(c.most_common(top)), dtype="int64")


def shared_keywords(records: list[Record]) -> dict[str, list[str]]:
    """Keywords that appear in two or more figures -> the figures that share them."""
    idx: dict[str, list[str]] = defaultdict(list)
    for r in records:
        for t in {t.strip().lower() for t in r.fi.knowledge_base_tags if t.strip()}:
            idx[t].append(r.label)
    shared = {k: v for k, v in idx.items() if len(v) > 1}
    return dict(sorted(shared.items(), key=lambda kv: (-len(kv[1]), kv[0])))


def highlights_dataframe(records: list[Record]) -> pd.DataFrame:
    rows = [
        {"Figure": r.label, "Page": r.page, "Highlight": h}
        for r in records
        for h in r.fi.quantitative_highlights
    ]
    return pd.DataFrame(rows, columns=["Figure", "Page", "Highlight"])


def matches(r: Record, query: str) -> bool:
    q = query.strip().lower()
    if not q:
        return True
    hay = " ".join(
        [
            r.title,
            r.fi.key_finding,
            r.fi.biological_significance,
            " ".join(r.fi.knowledge_base_tags),
            " ".join(r.fi.variables_compared),
            " ".join(r.fi.quantitative_highlights),
        ]
    ).lower()
    return all(word in hay for word in q.split())


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


def build_markdown_report(records: list[Record], source_name: str) -> str:
    lines = [f"# Figure intelligence report", "", f"Source: {source_name}", f"Charts analysed: {len(records)}", ""]
    for r in records:
        lines += [f"## {r.label}: {r.title}", ""]
        meta = [f"Page {r.page}" if r.page else None, ", ".join(r.chart_types) or None]
        lines += [" | ".join(m for m in meta if m), "", f"**Key finding.** {r.fi.key_finding}", ""]
        if r.fi.variables_compared:
            lines += ["**Variables compared**", *[f"- {v}" for v in r.fi.variables_compared], ""]
        if r.fi.quantitative_highlights:
            lines += ["**Quantitative highlights**", *[f"- {h}" for h in r.fi.quantitative_highlights], ""]
        lines += [f"**Significance.** {r.fi.biological_significance}", ""]
        if r.fi.knowledge_base_tags:
            lines += [f"**Keywords:** {', '.join(r.fi.knowledge_base_tags)}", ""]
    return "\n".join(lines)


def build_json(records: list[Record]) -> str:
    payload = []
    for r in records:
        item = r.fi.model_dump()
        item["label"] = r.label
        item["page_number"] = r.page
        item["title"] = r.title
        if r.ex:
            item["x_axis"], item["y_axis"], item["caption"] = r.ex.x_axis, r.ex.y_axis, r.ex.caption
        payload.append(item)
    return json.dumps(payload, indent=2, default=str)


# ---------------------------------------------------------------------------
# Ask the paper (grounded Q&A over the figure intelligence)
# ---------------------------------------------------------------------------

SUGGESTED_QUESTIONS = [
    "What are the main conclusions across all figures?",
    "Which figures report statistically significant differences?",
    "Which experimental groups or conditions are compared most often?",
]


def _context(records: list[Record]) -> str:
    return json.dumps(
        [
            {
                "figure": r.label,
                "page": r.page,
                "title": r.title,
                "chart_type": r.fi.chart_type,
                "key_finding": r.fi.key_finding,
                "variables_compared": r.fi.variables_compared,
                "quantitative_highlights": r.fi.quantitative_highlights,
                "biological_significance": r.fi.biological_significance,
                "keywords": r.fi.knowledge_base_tags,
                "caption": r.ex.caption if r.ex else None,
                "conditions": r.ex.conditions if r.ex else [],
            }
            for r in records
        ],
        ensure_ascii=False,
    )


def ask_paper(client, question: str, records: list[Record], history: list[dict]) -> str:
    """Answer a question using only the analysed figures as evidence."""
    model = os.getenv("MISTRAL_CHAT_MODEL", "mistral-small-latest")
    system = (
        "You answer questions about the figures of one scientific paper. "
        "Use only the figure data below. Cite figures like (Fig. 2). "
        "If the data does not cover the question, say so plainly. Keep answers concise.\n\n"
        f"FIGURE DATA:\n{_context(records)}"
    )
    messages = [{"role": "system", "content": system}, *history[-8:], {"role": "user", "content": question}]
    resp = client.chat.complete(model=model, messages=messages, temperature=0.2)
    content = resp.choices[0].message.content
    if isinstance(content, list):  # SDK may return content chunks
        content = "".join(getattr(c, "text", "") or "" for c in content)
    return content or "No answer was returned."