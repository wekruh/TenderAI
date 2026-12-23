"""Single-page CPU Docling conversion. Run only inside the monitored worker."""
import argparse
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("TENDERAI_STAGE11_MONITORED") != "1":
        raise RuntimeError("Monitored worker required")
    if args.page < 1 or not args.pdf.is_file() or args.output.exists():
        raise ValueError("Invalid page, input, or existing output")
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions()
    options.do_ocr = False
    options.do_table_structure = True
    options.accelerator_options = AcceleratorOptions(num_threads=1, device=AcceleratorDevice.CPU)
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    result = converter.convert(args.pdf, page_range=(args.page, args.page))
    args.output.write_text(json.dumps(result.document.export_to_dict(), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
