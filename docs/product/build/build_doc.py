"""Build SVR_System_Product_and_Technical_Specification.docx and .pdf.

Usage:
    python build_doc.py <fig_dir> [--no-pdf]
"""
import argparse
from pathlib import Path

from docx.shared import Pt

from build_lib import HEAD_FONT, Spec
from content1 import CH1, CH2, CH3, CH4, EXEC
from content2 import CH5, CH6, CH7, CH8
from content3 import APP_A, APP_B, APP_C, APP_D, CH9, CH10, CH11, CH12, CH13


def add_front_matter(spec: Spec, toc_anchor=False) -> None:
    spec.page_break()
    control = spec.h2("Project Information")
    for run in control.runs:
        run.font.size = Pt(20)
    spec.p(
        "SadaOps is a multi-agent AI platform for Egyptian telecom customer care, developed as Smart Voicemail Router (SVR). "
        "It transcribes Egyptian Arabic "
        "voicemail, classifies and prioritizes cases, routes work across departments, and tracks response deadlines. Specialists "
        "get case-specific guidance from Sada, the platform's AI assistant, and record outcomes. Supervisors monitor their queues and performance, while administrators "
        "track service performance across departments. Resolved callbacks can inform guidance on future cases.",
        after=14,
    )
    spec.p(
        "**Deployment**\nSelf-hosted, single-tenant deployment with local inference.",
        after=12,
    )
    spec.p(
        "**Technology stack**\nCohere Arabic ASR INT8, MARBERTv2 ONNX INT8, "
        "Gemma 3 4B via Ollama, and PostgreSQL with pgvector.",
        after=17,
    )

    spec.h2("Project Team")
    spec.table(
        None,
        ["Team member", "Area of responsibility"],
        [
            ["Hazem Elerefy", "Training lead, dataset curation, model selection, and production platform architecture"],
            ["Esraa Azzawy", "Dialectal speech and MARBERTv2 single-task text classification"],
            ["Aya Shaaban", "ML infrastructure, evaluation harness, and quality gate verification"],
            ["Ibthal Ahmed", "Priority scoring, telecom skill matrix, and callback routing"],
            ["Ahmed Arafa", "Systems integration and end-to-end workflow validation"],
        ],
        [5.4, 11.0],
        first_col_bold=True,
        font=10.5,
        row_padding=145,
    )

    spec.page_break()
    spec.p("**Table of Contents**", size=23, keep_next=True, after=11, font_name=HEAD_FONT)
    spec.toc(anchor=toc_anchor)

    spec.h2("Figure Index")
    spec.table(
        None,
        ["Figure", "Title"],
        [
            ["Figure 3.1", "The six stations of the case journey (intake to solved or closed)"],
            ["Figure 4.1", "Operating hierarchy: Operations Admin, four Department Supervisors, and specialists"],
            ["Figure 4.2", "Sada, the SadaOps AI assistant"],
            ["Figure 6.1", "Callback analysis and retrieval of prior outcomes"],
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
    parser.add_argument("--output-dir", type=Path, help="Write the document to a separate directory")
    parser.add_argument("--toc-anchor", action="store_true", help="Mark the contents location for an external renderer")
    args = parser.parse_args()

    build_dir = Path(__file__).resolve().parent
    product_dir = build_dir.parent
    repo_root = product_dir.parent.parent
    logo_path = repo_root / "frontend" / "public" / "brand" / "svr-app-icon-primary.png"
    if not logo_path.exists():
        raise FileNotFoundError(f"Logo not found: {logo_path}")

    output_dir = args.output_dir or product_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    docx_path = output_dir / "SVR_System_Product_and_Technical_Specification.docx"
    pdf_path = docx_path.with_suffix(".pdf")

    spec = Spec(
        title="SadaOps | Product and Technical Specification",
        running_title="SADAOPS",
        fig_dir=args.fig_dir,
    )
    spec.header_footer(spec.doc.sections[0])

    spec.cover(
        logo_path=logo_path,
        title="SadaOps",
        project_name="Multi-Agent AI Platform for Telecom Customer Care",
        subtitle="Automated case routing, role-based copilots, and service performance monitoring",
        document_type="Product and Technical Specification",
        team="SadaOps Engineering Team",
        date="5 December 2026",
    )

    add_front_matter(spec, toc_anchor=args.toc_anchor)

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
