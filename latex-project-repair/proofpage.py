"""Render selected pages of the delivered PDF with Poppler for visual layout review."""
import re
import shutil
import struct
import subprocess
from pathlib import Path


def previews(pdf, folder, pages):
    report = {"pages": [], "issues": []}
    if not shutil.which("pdftoppm") or not shutil.which("pdfinfo"):
        report["issues"].append("Poppler PDF raster preview tools unavailable")
        return report
    folder.mkdir(parents=True, exist_ok=True)
    try:
        info = subprocess.check_output(["pdfinfo", str(pdf)], text=True, timeout=30)
        count = int(re.search(r"(?m)^Pages:\s*(\d+)", info)[1])
        report["page_count"] = count
        for number in sorted(set(pages)):
            if not 1 <= number <= count:
                report["issues"].append("Requested preview page outside document: " + str(number))
                continue
            stem = folder / ("page-" + str(number))
            subprocess.run(["pdftoppm", "-f", str(number), "-l", str(number), "-r", "96",
                            "-singlefile", "-png", str(pdf), str(stem)], check=True, timeout=40,
                           capture_output=True)
            image = stem.with_suffix(".png")
            header = image.read_bytes()[:24]
            if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
                raise ValueError("Preview file has no readable PNG header")
            width, height = struct.unpack(">II", header[16:24])
            report["pages"].append(dict(page=number, path="preview/"+image.name,width=width,height=height))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        report["issues"].append(str(exc))
    return report
