"""Build SVR_System_Product_and_Technical_Specification.docx and .pdf.

Usage:
    python build_doc.py <fig_dir> [--no-pdf]
"""
import argparse
from pathlib import Path

from docx.shared import Pt

from build_lib import Spec
from content1 import CH1, CH2, CH3, CH4, EXEC
from content2 import CH5, CH6, CH7, CH8
from content3 import APP_A, APP_B, APP_C, APP_D, CH9, CH10, CH11, CH12, CH13


def add_front_matter(spec: Spec) -> None:
    spec.page_break()
    spec.h2("Document Control")
    spec.p(
        "This specification defines the production architecture, role hierarchy, self-improving agent workflows, "
        "verification evidence and pilot acceptance criteria for SVR System."
    )
    spec.table(
        "Document control metadata",
        ["Field", "Value"],
        [
            ["Product Name", "SVR System (Smart Voicemail Router)"],
            ["Document Type", "Product & Technical Specification"],
            ["Version", "4.0 (Production Candidate Baseline)"],
            ["Release Date", "5 December 2026"],
            ["Target Market", "Telecom Customer Care Operations (Egypt)"],
            ["Deployment Model", "Self-Hosted, Single-Tenant, Local-First AI"],
            ["Runtime Baseline", "Cohere Arabic ASR INT8 + MARBERTv2 ONNX INT8 + Gemma 3 4B (Ollama) + PostgreSQL/pgvector"],
            ["Status", "Submitted for Operator Review & Pilot Acceptance"],
        ],
        [4.8, 11.6],
        first_col_bold=True,
    )

    spec.h2("Revision History")
    spec.table(
        "Document evolution summary",
        ["Version", "Date", "Summary of major scope"],
        [
            ["1.0", "18 Nov 2026", "Initial prototype architecture and voicemail routing concept"],
            ["2.0", "28 Nov 2026", "Production PRD & deployment baseline: Cohere ASR INT8, MARBERTv2 ONNX seed 99, DPIA alignment, and fallback adjudication"],
            ["3.0", "05 Dec 2026", "Four-department routing, SLA countdowns, workforce scorecards, callback studio, dual-speaker diarization, and strict RBAC"],
            ["4.0", "05 Dec 2026", "Restored brand visual system, role-adapted AI workspace, multimodal Gemma 3 4B, System Performance dashboard & 6-station trace"],
        ],
        [2.0, 2.8, 11.6],
        first_col_bold=True,
    )

    spec.page_break()
    toc_title = spec.p("**Table of Contents**", size=14.5, keep_next=True, after=5)
    toc_title.paragraph_format.space_before = Pt(4)
    spec.p("Page numbers below are synchronized with the rendered layout.", color=None, italic=True, size=9.5)
    spec.toc()

    spec.h2("Figure Index")
    spec.table(
        "Architecture and verification figures included in this specification",
        ["Figure", "Title"],
        [
            ["Figure 3.1", "The six stations of the case journey (intake to solved or closed)"],
            ["Figure 4.1", "Operating hierarchy: Operations Admin, four Department Supervisors, and specialists"],
            ["Figure 6.1", "Self-improving callback learning loop (solved playbooks and follow-up anti-patterns)"],
            ["Figure 7.1", "Six-layer self-hosted platform architecture"],
            ["Figure 7.2", "End-to-end identifier chain linking voicemail, ticket, call, report and memory"],
            ["Figure 9.1", "Deployed ONNX INT8 vs PyTorch FP32 MARBERTv2 (seed 99) validation macro-F1 versus release gates"],
            ["Figure 9.2", "Controlled 36-ticket pipeline latency comparison (28 Nov 2026 baseline, qwen2.5:3b) versus 30-second p95 SLA target"],
        ],
        [2.8, 13.6],
        first_col_bold=True,
    )


def export_word_pdf(docx_path: Path, pdf_path: Path) -> int:
    import win32com.client

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = None
    pages = 0
    try:
        doc = word.Documents.Open(str(docx_path.resolve()))
        doc.Repaginate()
        for toc in doc.TablesOfContents:
            toc.Update()
        doc.Fields.Update()
        doc.Repaginate()
        pages = int(doc.ComputeStatistics(2))  # wdStatisticPages
        doc.Save()
        doc.ExportAsFixedFormat(
            OutputFileName=str(pdf_path.resolve()),
            ExportFormat=17,  # wdExportFormatPDF
            OpenAfterExport=False,
            OptimizeFor=0,
            Range=0,
            Item=0,
            IncludeDocProps=True,
            KeepIRM=True,
            CreateBookmarks=1,  # wdExportCreateHeadingBookmarks
            DocStructureTags=True,
            BitmapMissingFonts=True,
            UseISO19005_1=False,
        )
    finally:
        if doc is not None:
            doc.Close(False)
        word.Quit(False)
    return pages


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("fig_dir", help="Directory containing generated PNG figures")
    parser.add_argument("--no-pdf", action="store_true", help="Skip Microsoft Word COM PDF export")
    args = parser.parse_args()

    build_dir = Path(__file__).resolve().parent
    product_dir = build_dir.parent
    repo_root = product_dir.parent.parent
    logo_path = repo_root / "frontend" / "public" / "brand" / "svr-app-icon-primary.png"
    if not logo_path.exists():
        raise FileNotFoundError(f"Logo not found: {logo_path}")

    docx_path = product_dir / "SVR_System_Product_and_Technical_Specification.docx"
    pdf_path = product_dir / "SVR_System_Product_and_Technical_Specification.pdf"

    spec = Spec(
        title="Product & Technical Specification",
        running_title="SVR SYSTEM  |  AI-AUTOMATED TELECOM CARE OPERATIONS PLATFORM",
        version="4.0",
        fig_dir=args.fig_dir,
    )
    spec.header_footer(spec.doc.sections[0])

    spec.cover(
        logo_path=logo_path,
        title="AI-Automated Telecom Care\nOperations Platform",
        subtitle="Product & Technical Specification  |  Egyptian Arabic Voicemail Intelligence, Multi-Agent Copilot & Performance Governance",
        tagline="From raw customer voicemail to resolved case, organizational memory, and full management visibility.",
        meta_rows=[
            ("Product", "SVR System (Smart Voicemail Router)"),
            ("Release", "Version 4.0 (Production Candidate)"),
            ("Date", "5 December 2026"),
            ("Target Domain", "Egyptian Telecommunications Customer Care"),
            ("Deployment", "Self-Hosted, Single-Tenant, Local-First AI (6 GB GPU / CPU)"),
            ("Security & Privacy", "Fernet Audio Encryption, Loopback AI, Egyptian Law 151/2020 Alignment"),
        ],
    )

    add_front_matter(spec)

    for section in (
        EXEC,
        CH1,
        CH2,
        CH3,
        CH4,
        CH5,
        CH6,
        CH7,
        CH8,
        CH9,
        CH10,
        CH11,
        CH12,
        CH13,
        APP_A,
        APP_B,
        APP_C,
        APP_D,
    ):
        spec.render(section)

    try:
        spec.save(docx_path)
    except PermissionError:
        docx_path = product_dir / "SVR_System_Product_and_Technical_Specification_Audited.docx"
        pdf_path = product_dir / "SVR_System_Product_and_Technical_Specification_Audited.pdf"
        spec.save(docx_path)
        print("Canonical DOCX locked by open viewer; wrote Audited build instead.")
    print(f"DOCX saved: {docx_path}")

    if not args.no_pdf:
        pages = export_word_pdf(docx_path, pdf_path)
        print(f"PDF exported: {pdf_path} ({pages} pages)")


if __name__ == "__main__":
    main()
