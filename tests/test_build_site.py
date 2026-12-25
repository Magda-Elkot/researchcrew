"""Tests for scripts/build_site.py: the static demo page is built from repo files, escaped."""

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402


def report_data(language: str = "en", **report: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "title": "Solar <b>power</b>",
        "language": language,
        "executive_summary": "Costs fell [1].",
        "sections": [{"heading": "Costs", "body_markdown": "Costs fell **fast** [1]."}],
        "citations": [
            {"number": 1, "source": "irena-2023", "title": "IRENA", "evidence_id": "sq1-e1"}
        ],
    }
    evidence = {
        "id": "sq1-e1",
        "sub_question_id": "sq1",
        "claim": "Costs fell.",
        "snippet": "Solar costs fell <quickly> & steadily.",
        "source_type": "doc",
        "source": "irena-2023",
    }
    return {"question": "Why? <script>", "report": {**values, **report}, "evidence": [evidence]}


def test_mermaid_blocks_are_the_readme_diagrams() -> None:
    blocks = build_site.mermaid_blocks((ROOT / "README.md").read_text(encoding="utf-8"))
    assert len(blocks) == 2
    assert blocks[0].startswith("flowchart LR")
    assert blocks[1].startswith("flowchart TD")


def test_body_html_escapes_and_links_citations() -> None:
    out = build_site.body_html("A <script>x</script> claim [2].\n\n- one [1]\n- **two**", "en")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert '<a class="cite" href="#en-c2">[2]</a>' in out
    assert "<ul><li>one" in out
    assert "<strong>two</strong>" in out


def test_report_html_escapes_everything_and_shows_the_quote() -> None:
    out = build_site.report_html(report_data(), "ex")
    assert "<b>power</b>" not in out and "&lt;b&gt;power&lt;/b&gt;" in out
    assert "<script>" not in out
    assert 'id="ex-c1"' in out
    assert "Solar costs fell &lt;quickly&gt; &amp; steadily." in out
    assert 'dir="rtl"' not in out


def test_arabic_report_is_right_to_left_with_arabic_reference_heading() -> None:
    out = build_site.report_html(report_data("ar", title="الطاقة"), "ar")
    assert '<article class="report" lang="ar" dir="rtl">' in out
    assert "المراجع" in out


def test_eval_html_takes_the_status_and_the_first_table() -> None:
    results = (
        "# Evaluation results\n\nStatus: **in progress: 4 of 52** runs\n\n## By configuration\n\n"
        "| Config | Runs |\n|---|---|\n| sequential | 1 |\n| <i>x</i> | 2 |\n\n"
        "## By language\n\n| Config | Runs |\n|---|---|\n| other | 9 |\n"
    )
    out = build_site.eval_html(results)
    assert "Status: in progress: 4 of 52 runs" in out
    assert "<td>sequential</td>" in out
    assert "&lt;i&gt;x&lt;/i&gt;" in out
    assert "other" not in out  # only the first table


def test_assets_are_shown_only_when_they_exist(tmp_path: Path) -> None:
    assets, out = tmp_path / "assets-src", tmp_path / "out"
    assets.mkdir()
    assert build_site.assets_html(assets, out) == ""
    (assets / "demo.gif").write_bytes(b"GIF89a")
    html = build_site.assets_html(assets, out)
    assert '<img src="assets/demo.gif"' in html
    assert "langfuse-trace.png" not in html
    assert (out / "assets" / "demo.gif").read_bytes() == b"GIF89a"


def fake_root(tmp_path: Path, template: str) -> Path:
    root = tmp_path / "repo"
    for sub in ("examples", "evals", "site", "docs"):
        (root / sub).mkdir(parents=True)
    shutil.copyfile(ROOT / "README.md", root / "README.md")
    (root / "evals" / "results.md").write_text("Status: **x**\n", encoding="utf-8")
    (root / "site" / "template.html").write_text(template, encoding="utf-8")
    return root


def test_report_text_that_looks_like_a_placeholder_is_not_filled(tmp_path: Path) -> None:
    root = fake_root(tmp_path, "<main>{{EXAMPLES}}</main><div>{{EVAL}}</div>")
    data = report_data(executive_summary="See {{EVAL}} here [1].")
    (root / "examples" / "en-x.json").write_text(json.dumps(data), encoding="utf-8")
    page = build_site.build(root, root / "site").read_text(encoding="utf-8")
    assert "See {{EVAL}} here" in page  # inserted text is never scanned again
    assert page.count("Status: x") == 1


def test_unknown_placeholder_in_the_template_fails_the_build(tmp_path: Path) -> None:
    root = fake_root(tmp_path, "{{EXAMPLES}} {{TYPO}}")
    with pytest.raises(ValueError, match="TYPO"):
        build_site.build(root, root / "site")


def test_build_the_real_page(tmp_path: Path) -> None:
    page = build_site.build(ROOT, tmp_path).read_text(encoding="utf-8")
    assert page.startswith("<!DOCTYPE html>")
    assert "{{" not in page
    assert page.count('<pre class="mermaid">') == 2
    assert "<summary>English report</summary>" in page
    assert "<summary>Arabic report</summary>" in page
    assert page.index("English report") < page.index("Arabic report")
    assert page.count("<script") == 1  # only the pinned Mermaid module
    assert build_site.MERMAID_URL in page
