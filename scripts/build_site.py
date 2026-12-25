"""Build the static demo page `site/index.html` (Phase 7) from the project's own files.

Sources, so the page can't drift from the repo: the two Mermaid diagrams in README.md, the example
reports in examples/*.json, the status line and summary table of evals/results.md, and (if they
exist) docs/assets/demo.gif and docs/assets/langfuse-trace.png. The page calls no API and needs
no keys; GitHub Pages serves it (.github/workflows/pages.yml builds it on every push to main).

Every piece of text from the sources is HTML-escaped: report text comes from models and web
pages, so it must never be able to add HTML or scripts to the page. Only the Mermaid library is
loaded from a CDN (pinned, your choice 2026-12-25, DECISIONS #118).

Usage: `uv run python scripts/build_site.py` (or `make site`) -> site/index.html
"""

import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # so `app` imports when run as a plain script

from app.schemas import EvidenceItem, Report  # noqa: E402

REPO_URL = "https://github.com/Magda-Elkot/researchcrew"
MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.esm.min.mjs"
ASSETS = (
    ("demo.gif", "ResearchCrew demo: a question, live agent progress and the finished report"),
    ("langfuse-trace.png", "One research run in Langfuse: crews, agents, LLM and tool spans"),
)
LANGUAGE_NAMES = {"en": "English", "ar": "Arabic"}

_MERMAID = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
_MARKER = re.compile(r"\[(\d+)\]")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def mermaid_blocks(readme: str) -> list[str]:
    """The Mermaid diagrams of the README, in order."""
    return [block.strip() for block in _MERMAID.findall(readme)]


def inline(text: str, anchor: str) -> str:
    """Escaped text with **bold** and [n] markers linked to the citation list."""
    out = _BOLD.sub(r"<strong>\1</strong>", esc(text))
    return _MARKER.sub(rf'<a class="cite" href="#{anchor}-c\1">[\1]</a>', out)


def body_html(markdown: str, anchor: str) -> str:
    """The small Markdown subset reports use: paragraphs, "- " lists, **bold**, [n]."""
    parts = []
    for block in re.split(r"\n\s*\n", markdown.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if lines and all(line.startswith(("- ", "* ")) for line in lines):
            items = "".join(f"<li>{inline(line[2:], anchor)}</li>" for line in lines)
            parts.append(f"<ul>{items}</ul>")
        elif lines:
            parts.append(f"<p>{inline(' '.join(lines), anchor)}</p>")
    return "\n".join(parts)


def report_html(data: dict[str, object], anchor: str) -> str:
    """One example report: question, title, summary, sections, citations with their quotes."""
    report = Report.model_validate(data["report"])
    raw_evidence = data.get("evidence")
    items = raw_evidence if isinstance(raw_evidence, list) else []
    evidence = {item.id: item for item in map(EvidenceItem.model_validate, items)}
    rtl = ' dir="rtl"' if report.language == "ar" else ""
    sections = "\n".join(
        f"<h4>{esc(section.heading)}</h4>\n{body_html(section.body_markdown, anchor)}"
        for section in report.sections
    )
    citations = []
    for citation in report.citations:
        item = evidence.get(citation.evidence_id)
        quote = (
            f'<details><summary>Quote</summary><blockquote dir="auto">{esc(item.snippet)}'
            "</blockquote></details>"
            if item
            else ""
        )
        citations.append(
            f'<li id="{anchor}-c{citation.number}" value="{citation.number}">'
            f"{esc(citation.title)} · <code>{esc(citation.source)}</code>{quote}</li>"
        )
    return f"""<article class="report" lang="{esc(report.language)}"{rtl}>
<p class="question">{esc(str(data.get("question", "")))}</p>
<h3>{esc(report.title)}</h3>
<p class="summary">{inline(report.executive_summary, anchor)}</p>
{sections}
<h4>{"المراجع" if report.language == "ar" else "References"}</h4>
<ol class="citations">{"".join(citations)}</ol>
</article>"""


def examples_html(folder: Path) -> str:
    """All example reports, English first, each in a collapsible block (the first one open)."""
    loaded = []
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        language = str(data["report"]["language"])
        loaded.append((language != "en", path.stem, language, data))
    blocks = []
    for number, (_, stem, language, data) in enumerate(sorted(loaded)):
        name = LANGUAGE_NAMES.get(language, language)
        source = f"{REPO_URL}/blob/main/examples/{stem}.json"
        blocks.append(
            f'<details class="example"{" open" if number == 0 else ""}>'
            f"<summary>{esc(name)} report</summary>\n{report_html(data, stem)}\n"
            f'<p class="meta">Unedited output · <a href="{esc(source)}">full JSON</a> '
            "(plan, evidence, findings, review, tokens, cost)</p></details>"
        )
    return "\n".join(blocks)


def eval_html(results_md: str) -> str:
    """The status line and the first table ("By configuration") of evals/results.md."""
    status = next((line for line in results_md.splitlines() if line.startswith("Status:")), "")
    status = status.replace("**", "").replace("`", "")
    rows = []
    in_table = False
    for line in results_md.splitlines():
        if line.startswith("|"):
            in_table = True
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if not all(set(cell) <= {"-", ":"} for cell in cells):
                rows.append(cells)
        elif in_table:
            break  # only the first table
    if not rows:
        return f"<p>{esc(status)}</p>"
    head = "".join(f"<th>{esc(cell)}</th>" for cell in rows[0])
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>" for row in rows[1:]
    )
    return (
        f'<p class="status">{esc(status)}</p>\n<div class="scroll"><table><thead><tr>{head}'
        f"</tr></thead><tbody>{body}</tbody></table></div>"
    )


def assets_html(assets_dir: Path, out_dir: Path) -> str:
    """Screenshot and GIF, copied next to the page, only if they exist."""
    figures = []
    for name, alt in ASSETS:
        source = assets_dir / name
        if source.is_file():
            (out_dir / "assets").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, out_dir / "assets" / name)
            figures.append(
                f'<figure><img src="assets/{esc(name)}" alt="{esc(alt)}" loading="lazy">'
                f"<figcaption>{esc(alt)}</figcaption></figure>"
            )
    return "\n".join(figures)


def build(root: Path, out_dir: Path) -> Path:
    readme = (root / "README.md").read_text(encoding="utf-8")
    diagrams = "\n".join(
        f'<pre class="mermaid">{esc(block)}</pre>' for block in mermaid_blocks(readme)
    )
    results = (root / "evals" / "results.md").read_text(encoding="utf-8")
    out_dir.mkdir(parents=True, exist_ok=True)
    media = assets_html(root / "docs" / "assets", out_dir)
    template = (root / "site" / "template.html").read_text(encoding="utf-8")
    values = {
        "REPO_URL": esc(REPO_URL),
        "MERMAID_URL": esc(MERMAID_URL),
        "DIAGRAMS": diagrams,
        "MEDIA": media,
        "EXAMPLES": examples_html(root / "examples"),
        "EVAL": eval_html(results),
    }
    unknown = set(_PLACEHOLDER.findall(template)) - set(values)
    if unknown:
        raise ValueError(f"unknown placeholders in site/template.html: {sorted(unknown)}")
    # One pass over the template: text inserted from reports is never scanned again.
    page = _PLACEHOLDER.sub(lambda match: values[match.group(1)], template)
    target = out_dir / "index.html"
    target.write_text(page, encoding="utf-8")
    return target


if __name__ == "__main__":
    written = build(ROOT, ROOT / "site")
    print(f"wrote {written.relative_to(ROOT)}")  # a CLI script's own output, not app logging
