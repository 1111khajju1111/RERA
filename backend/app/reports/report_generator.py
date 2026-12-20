"""Monochrome PDF, DOCX and XLSX compliance audit reports, generated from stored database records."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from docx import Document as DocxDocument
from docx.shared import Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.graphics.shapes import Drawing as RLDrawing, PolyLine, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BLACK = colors.HexColor("#000000")
INK = colors.HexColor("#191919")
MID = colors.HexColor("#777777")
LIGHT = colors.HexColor("#BDBDBD")
OFF = colors.HexColor("#F2F2F2")

DISCLAIMER = (
    "This report is preliminary decision support produced automatically from uploaded drawings and configured rule "
    "sets. It is NOT statutory approval, building permission, RERA registration or structural sign-off. Findings based "
    "on rules marked anything other than VERIFIED have not been confirmed against official gazetted documents. Every "
    "automated finding must be verified by a qualified, licensed professional before it is relied on."
)

STATUS_SYMBOL = {"PASS": "✓ PASS", "FAIL": "✕ FAIL", "NOT DETECTED": "○ NOT DETECTED",
                 "NEEDS REVIEW": "◐ NEEDS REVIEW", "NOT APPLICABLE": "– NOT APPLICABLE"}


TRACE_KIND = {"applicability": "Applies when", "selection": "Or when", "exception": "Exempt if", "requirement": "Requires"}
MARK = {True: "yes", False: "no", None: "unknown"}


def _trace_lines(trace: List[Dict[str, Any]]) -> List[str]:
    out = []
    for t in trace or []:
        out.append(f"{TRACE_KIND.get(t.get('kind'), t.get('kind'))} {t.get('id') or ''}: {t.get('text') or t.get('param')} "
                   f"→ {MARK.get(t.get('result'), t.get('result'))}. {t.get('reason') or ''}".strip())
    return out


def _fmt_val(v: Any) -> str:
    if isinstance(v, dict):
        return ", ".join(f"{k}={v[k]}" for k in ("value", "unit", "label", "object_type", "applies", "threshold") if k in v and v[k] is not None) or "—"
    return "—" if v is None else str(v)


def _logo() -> RLDrawing:
    d = RLDrawing(36, 36)
    d.add(Rect(0, 0, 36, 36, fillColor=BLACK, strokeColor=None))
    d.add(PolyLine([9, 9, 9, 22, 18, 28, 27, 22, 27, 9], strokeColor=colors.white, strokeWidth=2))
    d.add(PolyLine([14, 14, 17, 11, 23, 17], strokeColor=colors.white, strokeWidth=2))
    return d


def _location(p: Dict[str, Any]) -> str:
    parts = [p.get("local_authority"), p.get("city"), p.get("state"), "India"]
    return ", ".join(x for x in parts if x)


def generate_pdf_report(output_path: Path, data: Dict[str, Any]) -> None:
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36,
                            title="RERA AUDITOR AI — Compliance Audit Report")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=BLACK, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=BLACK, spaceBefore=10)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=INK)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, textColor=MID)
    cell = ParagraphStyle("c", parent=body, fontSize=7.5, leading=9.5)

    def P(x: Any, st=cell) -> Paragraph:
        return Paragraph(str("" if x is None else x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), st)

    head_cell = ParagraphStyle("hc", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)

    def table(rows: List[List[Any]], widths: List[float], header: bool = True) -> Table:
        cells = [[P(c, head_cell if (header and i == 0) else cell) for c in r] for i, r in enumerate(rows)]
        t = Table(cells, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, LIGHT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, OFF])]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), BLACK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        t.setStyle(TableStyle(style))
        return t

    story: List[Any] = []
    head = Table([[_logo(), Paragraph("<b>RERA AUDITOR AI</b><br/><font size=10 color='#777777'>Building Compliance Audit Report</font>", h1)]],
                 colWidths=[46, 477])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [head, Spacer(1, 4),
              Paragraph(f"Report format v{data.get('report_version', '—')} · report {data.get('report_id', '—')} · "
                        f"generated {data.get('generated_at') or datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · "
                        f"audit run {data['analysis_date']} · engine v{data.get('engine_version') or '—'}", small), Spacer(1, 6),
              table([["Important"], [DISCLAIMER]], [523])]

    proj = data["project"]
    story += [Paragraph("1. Project and location", h2), table([
        ["Field", "Value"],
        ["Project", proj["name"]],
        ["Location", _location(proj) or "Not specified"],
        ["Building category / occupancy", f"{proj['building_category']} / {proj.get('occupancy_type') or 'not specified'}"],
        ["Rule set", proj["jurisdiction"]],
        ["Regulatory coverage", f"{data.get('coverage', {}).get('status', '—')}: {data.get('coverage', {}).get('message', '')}"],
        ["Drawings", ", ".join(f"{d['title']} ({d['format']}, {d['units'] or 'units unknown'})" for d in data["drawings"]) or "None"],
    ], [150, 373])]

    meas = data.get("measurements") or []
    story += [Paragraph("2. Drawing details and extraction summary", h2)]
    if meas:
        story.append(table([["Measurement", "Value", "Basis", "How it was obtained", "Check needed"]] +
                           [[m["parameter"], f"{m['value']} {m.get('unit') or ''}", m["basis"], m.get("method") or m.get("source"),
                             "yes" if m["needs_verification"] else "no"] for m in meas], [120, 70, 85, 188, 60]))
        story.append(Paragraph("Basis: <b>verified by reviewer</b> = checked by a person; <b>measured</b> = read from closed "
                               "geometry in a drawing with known units; <b>inferred</b> = depends on an assumption (orientation, a "
                               "text label); <b>estimated</b> = an approximation. Estimated and inferred values are not exact.", small))
    else:
        story.append(P("No measurements have been extracted or supplied.", body))

    s = data["compliance_summary"]
    story += [Paragraph("3. Compliance summary", h2), table([
        ["Rules checked", "✓ PASS", "✕ FAIL", "○ NOT DETECTED", "◐ NEEDS REVIEW", "– NOT APPLICABLE"],
        [s["total_rules"], s["passed"], s["failed"], s["not_detected"], s["needs_review"], s.get("not_applicable", 0)],
    ], [80, 80, 80, 95, 95, 93]),
        Paragraph("NOT DETECTED means the drawing did not clearly show the information; it is never treated as PASS.", small)]

    def findings_table(items):
        rows = [["Rule", "Result", "Measured / required", "Explanation", "Source and verification"]]
        for f in items:
            mv = (f"{f['measured_value']} {f['unit'] or ''} / {f['required_value']} {f['unit'] or ''}"
                  if f["measured_value"] is not None else "not measured")
            src = f"{f.get('source_document') or '—'} {f.get('clause_ref') or ''} · rule v{f.get('rule_version') or '—'} · {f.get('rule_verification_status') or '—'}"
            rows.append([f"{f['rule_code']}\n{f['rule_name']}", STATUS_SYMBOL.get(f["status"], f["status"]), mv,
                         f.get("plain_explanation") or f["description"], src])
        return table(rows, [92, 70, 78, 160, 123])

    auto = [f for f in data["findings"] if not f.get("human_reviewed")]
    human = [f for f in data["findings"] if f.get("human_reviewed")]
    story.append(Paragraph("4. Automated findings (not yet reviewed by a person)", h2))
    story.append(findings_table(auto) if auto else P("None." if data["findings"] else "No compliance run has been recorded for this project yet.", body))
    story.append(Paragraph("5. Human-reviewed findings", h2))
    story.append(table([["Rule", "Result", "Review status"]] + [[f["rule_code"], STATUS_SYMBOL.get(f["status"], f["status"]), f["review_status"]] for f in human],
                       [150, 120, 253]) if human else P("No finding has been reviewed by a person yet.", body))

    evid = [f for f in data["findings"] if f["status"] in ("FAIL", "NEEDS REVIEW") and f.get("decision_trace")]
    if evid:
        story.append(Paragraph("6. Evidence: why each FAIL or NEEDS REVIEW was given", h2))
        story.append(table([["Rule", "Rule-engine reasoning (clause by clause)"]] +
                           [[f["rule_code"], "\n".join(_trace_lines(f["decision_trace"]))] for f in evid], [92, 431]))

    story.append(Paragraph("7. Regulatory references", h2))
    if data.get("applied_rules"):
        story.append(table(
            [["Rule", "Level", "Source", "Version", "Verification"]] +
            [[r["rule_code"], r.get("regulation_level") or "—", f"{r.get('source_document')} {r.get('clause_ref') or ''}",
              r.get("version"), r.get("verification_status")] for r in data["applied_rules"]],
            [90, 40, 263, 50, 80]))
    if data.get("unverified_rules"):
        story.append(table([["Unverified regulatory information"],
                            [f"{len(data['unverified_rules'])} of the applied rules have not been verified against official "
                             f"gazetted documents: {', '.join(data['unverified_rules'])}. Results based on them are a guide only."]], [523]))

    if data["corrections"]:
        story += [Paragraph("8. Suggested corrections (original drawing never modified)", h2), table(
            [["Proposal", "Status", "Original → suggested", "Reason"]] +
            [[c["title"], c["status"], f"{c.get('original') or {}} → {c.get('proposed') or {}}", c["rationale"]] for c in data["corrections"]],
            [130, 60, 150, 183])]

    if data.get("expert_reviews") or data.get("reviews"):
        story.append(Paragraph("9. Expert reviews and reviewer comments", h2))
        if data.get("expert_reviews"):
            story.append(table([["Date", "Reviewer", "Item", "Action", "System value → reviewer value", "Note"]] +
                               [[e["date"], e["reviewer"], f"{e['target']}: {e['field']}", e["action"],
                                 f"{_fmt_val(e['predicted'])} → {_fmt_val(e['expert'])}", e.get("note") or ""] for e in data["expert_reviews"]],
                               [70, 85, 95, 60, 128, 85]))
        if data.get("reviews"):
            story.append(table([["Date", "Decision", "Comment"]] + [[r["date"], r["decision"], r.get("notes") or ""] for r in data["reviews"]],
                               [100, 90, 333]))

    if data.get("evaluation_runs"):
        story.append(Paragraph("10. Evaluation metrics (system level, not specific to this project)", h2))
        story.append(table([["System", "Dataset", "Held-out test", "Headline metrics"]] +
                           [[r["system_name"], f"{r.get('dataset')}{' [synthetic]' if r.get('synthetic') else ''}",
                             "yes" if r.get("is_held_out_test") else "no",
                             ", ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in (r.get("headline") or {}).items())]
                            for r in data["evaluation_runs"]], [110, 150, 60, 203]))

    if data.get("map_context"):
        mc = data["map_context"]
        story += [Paragraph("11. Site context (preliminary, not official)", h2),
                  P(f"Coordinates {mc.get('latitude')}, {mc.get('longitude')} · {mc.get('verification_status')}. "
                    "Map data from OpenStreetMap and other public sources; not land ownership, zoning or title verification.", body)]

    story += [Paragraph("Limitations", h2), P(
        "Measurements come from automated drawing extraction and may be affected by drawing units, layer naming and "
        "drafting quality. Building height, occupancy and road width are often not present in a plan drawing and must be "
        "supplied by the user. Regulatory thresholds can change through amendments and notifications; check the effective "
        "version for this project's dates. AI explanations never change a PASS/FAIL result.", body), Spacer(1, 6),
        P(DISCLAIMER, small)]
    doc.build(story)


def generate_docx_report(output_path: Path, data: Dict[str, Any]) -> None:
    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10)
    style.font.color.rgb = RGBColor(0x19, 0x19, 0x19)
    doc.add_heading("RERA AUDITOR AI — Building Compliance Audit Report", level=0)
    proj = data["project"]
    doc.add_paragraph(DISCLAIMER).runs[0].italic = True
    doc.add_heading("Project and location", level=1)
    for k, v in [("Project", proj["name"]), ("Location", _location(proj) or "Not specified"),
                 ("Building category", proj["building_category"]), ("Rule set", proj["jurisdiction"]),
                 ("Regulatory coverage", f"{data.get('coverage', {}).get('status')} — {data.get('coverage', {}).get('message')}"),
                 ("Audit run", data["analysis_date"]),
                 ("Report", f"format v{data.get('report_version')} · id {data.get('report_id')} · generated {data.get('generated_at')}")]:
        doc.add_paragraph(f"{k}: {v}")
    doc.add_heading("Drawing details and extraction summary", level=1)
    for d in data["drawings"]:
        doc.add_paragraph(f"{d['title']} ({d['format']}, {d['units'] or 'units unknown'})", style="List Bullet")
    if data.get("measurements"):
        mt = doc.add_table(rows=1, cols=4)
        mt.style = "Table Grid"
        for i, h in enumerate(["Measurement", "Value", "Basis", "Check needed"]):
            mt.rows[0].cells[i].text = h
        for m in data["measurements"]:
            c = mt.add_row().cells
            c[0].text, c[1].text = m["parameter"], f"{m['value']} {m.get('unit') or ''}"
            c[2].text, c[3].text = m["basis"], "yes" if m["needs_verification"] else "no"
    doc.add_heading("Compliance summary", level=1)
    s = data["compliance_summary"]
    doc.add_paragraph(
        f"Rules checked {s['total_rules']} · PASS {s['passed']} · FAIL {s['failed']} · NOT DETECTED {s['not_detected']} · "
        f"NEEDS REVIEW {s['needs_review']} · NOT APPLICABLE {s.get('not_applicable', 0)}")
    doc.add_heading("Automated findings (not yet reviewed by a person) and human-reviewed findings", level=1)
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for i, h in enumerate(["Rule", "Result", "Measured / required", "Explanation", "Source / verification"]):
        t.rows[0].cells[i].text = h
    for f in data["findings"]:
        r = t.add_row().cells
        r[0].text = f"{f['rule_code']} — {f['rule_name']}"
        r[1].text = STATUS_SYMBOL.get(f["status"], f["status"])
        r[2].text = (f"{f['measured_value']} / {f['required_value']} {f['unit'] or ''}" if f["measured_value"] is not None else "not measured")
        r[3].text = f.get("plain_explanation") or f["description"]
        r[4].text = (f"{f.get('source_document') or ''} {f.get('clause_ref') or ''} · {f.get('rule_verification_status') or ''} · "
                     f"{'human-reviewed' if f.get('human_reviewed') else 'automated'}")
    evid = [f for f in data["findings"] if f["status"] in ("FAIL", "NEEDS REVIEW") and f.get("decision_trace")]
    if evid:
        doc.add_heading("Evidence: rule-engine reasoning", level=1)
        for f in evid:
            doc.add_paragraph(f["rule_code"], style="List Bullet")
            for line in _trace_lines(f["decision_trace"]):
                doc.add_paragraph(line, style="List Bullet 2")
    if data.get("unverified_rules"):
        doc.add_heading("Unverified regulatory information", level=1)
        doc.add_paragraph(f"Not verified against official documents: {', '.join(data['unverified_rules'])}.")
    if data["corrections"]:
        doc.add_heading("Suggested corrections", level=1)
        for c in data["corrections"]:
            doc.add_paragraph(f"[{c['status']}] {c['title']}: {c['rationale']}", style="List Bullet")
    if data.get("expert_reviews"):
        doc.add_heading("Expert reviews", level=1)
        for e in data["expert_reviews"]:
            doc.add_paragraph(f"{e['date']} — {e['reviewer']} — {e['action']} {e['target']} {e['field']}: "
                              f"{_fmt_val(e['predicted'])} → {_fmt_val(e['expert'])}. {e.get('note') or ''}", style="List Bullet")
    if data.get("reviews"):
        doc.add_heading("Reviewer comments", level=1)
        for rv in data["reviews"]:
            doc.add_paragraph(f"{rv['date']} — {rv['decision']}: {rv.get('notes') or ''}", style="List Bullet")
    doc.add_heading("Disclaimer", level=1)
    doc.add_paragraph(DISCLAIMER)
    doc.save(str(output_path))


def generate_xlsx_report(output_path: Path, data: Dict[str, Any]) -> None:
    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="000000")

    def header(ws, cols):
        ws.append(cols)
        for c in ws[ws.max_row]:
            c.font, c.fill = head_font, head_fill
            c.alignment = Alignment(vertical="top", wrap_text=True)

    ws = wb.active
    ws.title = "Findings"
    header(ws, ["Rule Code", "Rule Name", "Category", "Status", "Severity", "Measured", "Required", "Unit",
                "Explanation", "Source", "Clause", "Rule Version", "Rule Verification", "Review Status", "Finding Type", "Reasoning"])
    for f in data["findings"]:
        ws.append([f["rule_code"], f["rule_name"], f["category"], f["status"], f["severity"], f["measured_value"],
                   f["required_value"], f["unit"], f.get("plain_explanation") or f["description"], f.get("source_document"),
                   f.get("clause_ref"), f.get("rule_version"), f.get("rule_verification_status"), f["review_status"],
                   "human-reviewed" if f.get("human_reviewed") else "automated", " | ".join(_trace_lines(f.get("decision_trace") or []))])
    ws2 = wb.create_sheet("Summary")
    proj = data["project"]
    for k, v in [("Project", proj["name"]), ("Location", _location(proj)), ("Rule set", proj["jurisdiction"]),
                 ("Coverage", data.get("coverage", {}).get("status")), ("Audit run", data["analysis_date"]),
                 ("Report format version", data.get("report_version")), ("Report id", data.get("report_id")),
                 ("Generated", data.get("generated_at")),
                 ("Unverified rules applied", ", ".join(data.get("unverified_rules") or []) or "none"),
                 *[(k2.replace("_", " ").title(), v2) for k2, v2 in data["compliance_summary"].items()],
                 ("Disclaimer", DISCLAIMER)]:
        ws2.append([k, v])
    ws3 = wb.create_sheet("Corrections")
    header(ws3, ["Title", "Status", "Original", "Suggested", "Rationale"])
    for c in data["corrections"]:
        ws3.append([c["title"], c["status"], str(c.get("original") or {}), str(c.get("proposed") or {}), c["rationale"]])
    ws5 = wb.create_sheet("Measurements")
    header(ws5, ["Measurement", "Value", "Unit", "Basis", "Method", "Confidence", "Check needed"])
    for m in data.get("measurements") or []:
        ws5.append([m["parameter"], m["value"], m.get("unit"), m["basis"], m.get("method"), m.get("confidence"),
                    "yes" if m["needs_verification"] else "no"])
    ws6 = wb.create_sheet("Expert Reviews")
    header(ws6, ["Date", "Reviewer", "Item", "Field", "Action", "System value", "Reviewer value", "Note"])
    for e in data.get("expert_reviews") or []:
        ws6.append([e["date"], e["reviewer"], e["target"], e["field"], e["action"], _fmt_val(e["predicted"]), _fmt_val(e["expert"]), e.get("note")])
    ws4 = wb.create_sheet("Applied Rules")
    header(ws4, ["Rule", "Level", "Source", "Clause", "Version", "Verification"])
    for r in data.get("applied_rules", []):
        ws4.append([r["rule_code"], r.get("regulation_level"), r.get("source_document"), r.get("clause_ref"), r.get("version"), r.get("verification_status")])
    for sheet in wb.worksheets:
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = 22
    wb.save(str(output_path))
