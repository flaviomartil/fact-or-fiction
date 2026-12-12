"""Report formatters (text, json, jsonld, markdown, dark-mode HTML Dossier)."""

from __future__ import annotations

import html
import json
from typing import Any

from .models import BelnapValue, ConflictKind, CourtReport
from .storage import export_jsonld


def format_report(
    report: CourtReport,
    fmt: str = "text",
    no_color: bool = False,
    title: str = "Fact or Fiction — Bitemporal Evidence Court",
) -> str:
    """Render a CourtReport in the requested output format."""
    fmt_l = fmt.lower()
    if fmt_l == "json":
        return json.dumps(report.to_dict(), indent=2, sort_keys=True)
    if fmt_l == "jsonld":
        return json.dumps(export_jsonld(report), indent=2, sort_keys=True)
    if fmt_l == "markdown":
        return _render_markdown(report, title)
    if fmt_l == "html":
        return _render_html(report, title)
    return _render_text(report, no_color=no_color, title=title)


def _c(text: str, code: str, no_color: bool) -> str:
    if no_color:
        return text
    return f"\033[{code}m{text}\033[0m"


def _belnap_color(val: BelnapValue) -> str:
    return {
        BelnapValue.TRUE: "32",
        BelnapValue.FALSE: "31",
        BelnapValue.CONTESTED: "33",
        BelnapValue.UNKNOWN: "90",
    }[val]


def _render_text(report: CourtReport, no_color: bool, title: str) -> str:
    lines: list[str] = []
    lines.append(_c(f"=== {title} ===", "1;36", no_color))
    ctx = report.query_context
    if ctx.get("valid_at") or ctx.get("known_at"):
        lines.append(
            f"Bitemporal Slice: valid_at={ctx.get('valid_at') or 'ANY'} | "
            f"known_at={ctx.get('known_at') or 'LATEST'}"
        )
    lines.append(
        f"Receipts: {len(report.receipts)} | Assertions: {len(report.assertions)} | "
        f"Verdicts: {len(report.verdicts)} | ATMS Nogoods: {len(report.nogoods)}"
    )
    lines.append("")
    lines.append(_c("[1] Source Receipts (Immutable SHA-256 Spans)", "1;34", no_color))
    for r in report.receipts:
        status = _c("RETRACTED", "1;31", no_color) if r.retracted else _c("ACTIVE", "32", no_color)
        lines.append(
            f"  - {r.source_id} [{status}] sha256:{r.span_hash[:12]}.. "
            f"({r.char_start}-{r.char_end}) :: {r.title}"
        )
        if r.retracted and r.retraction_reason:
            lines.append(f"      Surgery Note: {r.retraction_reason}")

    lines.append("")
    lines.append(_c("[2] Contradiction Court Verdicts", "1;34", no_color))
    if not report.verdicts:
        lines.append("  (No pairwise comparisons in current slice.)")
    for v in report.verdicts:
        kind_col = "31" if v.kind == ConflictKind.CONTRADICTION else "32"
        lines.append(
            f"  - [{_c(v.kind.value, kind_col, no_color)}] "
            f"{v.assertion_a} vs {v.assertion_b} ({v.allen_relation}) -> {v.reason}"
        )

    lines.append("")
    lines.append(_c("[3] ATMS & 4-Valued Belnap Ledger", "1;34", no_color))
    for n in report.atms_nodes:
        b_str = _c(n.belnap.value, f"1;{_belnap_color(n.belnap)}", no_color)
        envs = ", ".join("{" + ",".join(e) + "}" for e in n.active_environments) or "{}"
        lines.append(
            f"  - {n.node_id} [{b_str}] {n.claim_key} => {n.summary_value} | active_envs={envs}"
        )

    if report.nogoods:
        lines.append("")
        lines.append(_c("[4] Minimal ATMS Nogoods", "1;33", no_color))
        for ng in report.nogoods:
            lines.append("  - nogood{" + ", ".join(ng) + "}")

    return "\n".join(lines)


def _render_markdown(report: CourtReport, title: str) -> str:
    out = [f"# {title}", ""]
    out.append(
        f"- **Receipts**: {len(report.receipts)}  \n"
        f"- **Assertions**: {len(report.assertions)}  \n"
        f"- **Verdicts**: {len(report.verdicts)}  \n"
        f"- **ATMS Nogoods**: {len(report.nogoods)}"
    )
    out.extend(["", "## ATMS & Belnap Ledger", "", "| Node | Claim | Belnap | Summary | Active Envs |", "|---|---|---|---|---|"])
    for n in report.atms_nodes:
        envs = ", ".join("{" + ",".join(e) + "}" for e in n.active_environments) or "{}"
        out.append(
            f"| `{n.node_id}` | {n.claim_key} | **{n.belnap.value}** | {n.summary_value} | `{envs}` |"
        )
    out.extend(["", "## Contradiction Court Verdicts", "", "| Pair | Kind | Allen | Reason |", "|---|---|---|---|"])
    for v in report.verdicts:
        out.append(
            f"| `{v.assertion_a}` vs `{v.assertion_b}` | `{v.kind.value}` | `{v.allen_relation}` | {v.reason} |"
        )
    return "\n".join(out)


def _render_html(report: CourtReport, title: str) -> str:
    data_json = json.dumps(report.to_dict(), sort_keys=True)
    esc_title = html.escape(title)

    receipt_cards = []
    for r in report.receipts:
        badge_cls = "badge-retracted" if r.retracted else "badge-active"
        badge_txt = "RETRACTED" if r.retracted else "ACTIVE"
        reason_html = (
            f'<div class="retract-note">ATMS Surgery: {html.escape(r.retraction_reason or "")}</div>'
            if r.retracted
            else ""
        )
        receipt_cards.append(
            f"""
            <div class="card receipt-card" data-status="{badge_txt}">
              <div class="card-head">
                <span class="mono">{html.escape(r.source_id)}</span>
                <span class="badge {badge_cls}">{badge_txt}</span>
              </div>
              <div class="card-title">{html.escape(r.title)}</div>
              <blockquote class="quote">"{html.escape(r.quote)}"</blockquote>
              <div class="meta-row">
                <span class="mono">sha256:{html.escape(r.span_hash[:16])}...</span>
                <span>chars {r.char_start}..{r.char_end}</span>
                <span>recorded {html.escape(r.recorded_at)}</span>
              </div>
              {reason_html}
            </div>
            """
        )

    verdict_rows = []
    for v in report.verdicts:
        v_cls = "badge-contested" if v.kind == ConflictKind.CONTRADICTION else "badge-true"
        verdict_rows.append(
            f"""
            <tr>
              <td class="mono">{html.escape(v.assertion_a)} vs {html.escape(v.assertion_b)}</td>
              <td><span class="badge {v_cls}">{html.escape(v.kind.value)}</span></td>
              <td class="mono">{html.escape(v.allen_relation)}</td>
              <td class="mono">{html.escape(v.unit_normalized_a)} | {html.escape(v.unit_normalized_b)}</td>
              <td>{html.escape(v.reason)}</td>
            </tr>
            """
        )

    atms_rows = []
    for n in report.atms_nodes:
        b_cls = f"badge-{n.belnap.value.lower()}"
        envs = ", ".join("{" + ",".join(e) + "}" for e in n.active_environments) or "{}"
        atms_rows.append(
            f"""
            <tr class="atms-row" data-belnap="{n.belnap.value}">
              <td class="mono">{html.escape(n.node_id)}</td>
              <td>{html.escape(n.claim_key)}</td>
              <td><span class="badge {b_cls}">{n.belnap.value}</span></td>
              <td>{html.escape(n.summary_value)}</td>
              <td class="mono">{html.escape(envs)}</td>
            </tr>
            """
        )

    nogood_html = (
        "".join(
            f'<span class="badge badge-contested mono">nogood{{{html.escape(", ".join(ng))}}}</span> '
            for ng in report.nogoods
        )
        or '<span class="muted">No active nogoods — belief state is consistent.</span>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc_title}</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131a2e;
    --panel-2: #19233d;
    --border: #293659;
    --text: #e6ecf8;
    --muted: #93a3c7;
    --accent: #60a5fa;
    --true: #22c55e;
    --false: #ef4444;
    --contested: #f59e0b;
    --unknown: #64748b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px;
    background: radial-gradient(circle at top right, #162040, var(--bg) 60%);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.5;
  }}
  .container {{ max-width: 1180px; margin: 0 auto; }}
  header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    border-bottom: 1px solid var(--border);
    padding-bottom: 16px;
    margin-bottom: 24px;
    flex-wrap: wrap;
    gap: 12px;
  }}
  h1 {{ margin: 0; font-size: 1.75rem; letter-spacing: -0.02em; }}
  .tagline {{ color: var(--muted); font-style: italic; margin-top: 4px; }}
  .stats {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .stat-pill {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 14px;
    font-size: 0.85rem;
  }}
  .stat-pill strong {{ color: var(--accent); font-size: 1.05rem; margin-right: 4px; }}
  .section {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 20px;
  }}
  h2 {{ margin: 0 0 14px 0; font-size: 1.15rem; color: var(--accent); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 14px; }}
  .card {{
    background: var(--panel-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px;
  }}
  .card-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
  .card-title {{ font-weight: 600; margin-bottom: 8px; }}
  .quote {{
    margin: 0 0 10px 0;
    padding: 8px 10px;
    border-left: 3px solid var(--accent);
    background: rgba(96, 165, 250, 0.08);
    font-size: 0.88rem;
    color: #cbd5e1;
  }}
  .meta-row {{ display: flex; justify-content: space-between; gap: 8px; font-size: 0.78rem; color: var(--muted); flex-wrap: wrap; }}
  .retract-note {{
    margin-top: 8px;
    padding: 6px 8px;
    border-radius: 6px;
    background: rgba(239, 68, 68, 0.14);
    color: #fca5a5;
    font-size: 0.82rem;
  }}
  .badge {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.03em;
  }}
  .badge-active, .badge-true {{ background: rgba(34, 197, 94, 0.16); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.4); }}
  .badge-retracted, .badge-false {{ background: rgba(239, 68, 68, 0.16); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.4); }}
  .badge-contested {{ background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.4); }}
  .badge-unknown {{ background: rgba(100, 116, 139, 0.2); color: #cbd5e1; border: 1px solid rgba(100, 116, 139, 0.4); }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.84rem; }}
  .muted {{ color: var(--muted); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; }}
  .filters {{ display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }}
  .filter-btn {{
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 5px 12px;
    cursor: pointer;
    font-size: 0.82rem;
  }}
  .filter-btn.active {{ border-color: var(--accent); color: var(--accent); }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>{esc_title}</h1>
      <div class="tagline">Facts have receipts. Beliefs have a history.</div>
    </div>
    <div class="stats">
      <div class="stat-pill"><strong>{len(report.receipts)}</strong> Receipts</div>
      <div class="stat-pill"><strong>{len(report.assertions)}</strong> Assertions</div>
      <div class="stat-pill"><strong>{len(report.verdicts)}</strong> Court Verdicts</div>
      <div class="stat-pill"><strong>{len(report.nogoods)}</strong> ATMS Nogoods</div>
    </div>
  </header>

  <section class="section">
    <h2>ATMS &amp; 4-Valued Belnap Justification Ledger</h2>
    <div class="filters">
      <button class="filter-btn active" onclick="filterBelnap('ALL', this)">All</button>
      <button class="filter-btn" onclick="filterBelnap('TRUE', this)">TRUE</button>
      <button class="filter-btn" onclick="filterBelnap('CONTESTED', this)">CONTESTED</button>
      <button class="filter-btn" onclick="filterBelnap('FALSE', this)">FALSE</button>
      <button class="filter-btn" onclick="filterBelnap('UNKNOWN', this)">UNKNOWN</button>
    </div>
    <table>
      <thead>
        <tr><th>Node</th><th>Claim (Subject | Predicate | Cohort | Location)</th><th>Belnap</th><th>Summary</th><th>Active ATMS Envs</th></tr>
      </thead>
      <tbody>
        {''.join(atms_rows)}
      </tbody>
    </table>
    <div style="margin-top: 12px;">
      <strong>Minimal Nogoods:</strong> {nogood_html}
    </div>
  </section>

  <section class="section">
    <h2>Contradiction Court (SI Units + Allen Intervals + Scope Gating)</h2>
    <table>
      <thead>
        <tr><th>Assertion Pair</th><th>Verdict</th><th>Allen</th><th>Normalized Units</th><th>Reasoning</th></tr>
      </thead>
      <tbody>
        {''.join(verdict_rows)}
      </tbody>
    </table>
  </section>

  <section class="section">
    <h2>Immutable Source Receipts</h2>
    <div class="grid">
      {''.join(receipt_cards)}
    </div>
  </section>
</div>
<script>
  window.__FOF_REPORT__ = {data_json};
  function filterBelnap(status, btn) {{
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.querySelectorAll('.atms-row').forEach(row => {{
      row.style.display = (status === 'ALL' || row.dataset.belnap === status) ? '' : 'none';
    }});
  }}
</script>
</body>
</html>
"""
