"""Convert explicitly supplied pages sequentially inside the monitored job."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--pages", type=int, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("TENDERAI_STAGE11_MONITORED") != "1":
        raise RuntimeError("Monitored worker required")
    for page in args.pages:
        subprocess.run([sys.executable, str(Path(__file__).with_name("stage11_docling.py")),
                        "--pdf", str(args.pdf), "--page", str(page), "--output",
                        str(args.output / f"doc-{args.pdf.stem}-{page}.json")], check=True)
