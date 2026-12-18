"""Local, review-only extraction from NVIDIA DGX system guide tables."""

import hashlib
import re
import subprocess
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from .equipment import SERVERS, Revision, Server, changes


class TableRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[str] = []
        self.cells: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []

    def handle_data(self, data: str) -> None:
        if self.cells is not None:
            self.cells.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "tr" and self.cells is not None:
            self.rows.append(" ".join(self.cells))
            self.cells = None


def read_pages(path: Path) -> list[str]:
    if path.suffix.lower() in (".html", ".htm"):
        parser = TableRows()
        parser.feed(path.read_text(encoding="utf8"))
        return ["\n".join(parser.rows)]
    if path.suffix.lower() != ".pdf":
        raise ValueError("Expected .pdf or .html")
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-f", "1", "-l", "24", str(path.resolve()), "-"],
            capture_output=True,
            timeout=25,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "PDF extraction failed. Install Poppler pdftotext and supply a readable local PDF."
        ) from exc
    return proc.stdout.decode("utf8").split("\f")


def extract(pages: list[str], model: str) -> tuple[Server, dict]:
    if model not in ("H100", "H200", "B200", "B300"):
        raise ValueError("Unknown DGX model")
    locations: dict[str, list[int]] = {}

    def match(label: str, pattern: str) -> tuple[str, ...]:
        hits = [
            (i, m.groups())
            for i, page in enumerate(pages, 1)
            for m in re.finditer(pattern, " ".join(page.split()))
        ]
        values = {v for _, v in hits}
        if len(values) != 1:
            raise ValueError(f"{model}: missing or conflicting {label}")
        locations[label] = sorted({i for i, _ in hits})
        return values.pop()

    power, unit = match(
        "power", r"200[-–]240 volts AC ([\d.]+) (kW|W) (?:system )?max\."
    )
    watts = float(power) * (1000 if unit == "kW" else 1)
    if not watts.is_integer():
        raise ValueError("Expected whole watts")
    if model == "B300":
        (count,) = match("gpu", r"(\d+) x NVIDIA B300 Blackwell Ultra GPUs")
        chips, gb = match("memory", r"GPU memory (\d+) x (\d+) GB")
        if chips != count:
            raise ValueError("Inconsistent GPU count")
        memory = int(chips) * int(gb)
        height, width, depth = match(
            "dimensions",
            r"System size \(H x W x L\) [^()]{1,80}\(([\d.]+) x ([\d.]+) x ([\d.]+) mm\)",
        )
        (rack_u,) = match("rack_u", r"Rack Units (\d+) RU")
    else:
        count, total = match(
            "gpu", rf"(\d+) x NVIDIA {model} GPUs that provide ([\d,]+) GB total"
        )
        memory = int(total.replace(",", ""))
        height, width, depth = (
            match(label, rf"{label} [\d.]+[”\"] \(([\d.]+) mm\)")[0]
            for label in ("Height", "Width", "Depth")
        )
        (rack_u,) = match("rack_u", r"Form Factor (\d+)U Rackmount")
    return Server.model_validate(
        dict(
            model=model,
            gpus=int(count),
            memory_gb=memory,
            system_max_w=int(watts),
            rack_u=int(rack_u),
            height_mm=float(height),
            width_mm=float(width),
            depth_mm=float(depth),
        )
    ), locations


def inspect_document(path: Path, model: str) -> dict:
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Document exceeds 64 MiB")
    spec, locations = extract(read_pages(path), model)
    previous = max(
        (r for r in SERVERS.values() if r.spec.model == model),
        key=lambda r: r.published,
        default=None,
    )
    return dict(
        status="review required",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        spec=spec.model_dump(),
        pdf_pages=locations if path.suffix.lower() == ".pdf" else None,
        compared_to=previous.key if previous else None,
        changes=changes(previous.spec, spec) if previous else None,
    )


def review_pair(
    html: Path, pdf: Path, model: str, published: str, retrieved: str
) -> dict:
    """Build a candidate without granting it trusted catalog status."""
    if html.suffix.lower() not in (".html", ".htm") or pdf.suffix.lower() != ".pdf":
        raise ValueError("Expected an HTML guide followed by its PDF edition")
    web = inspect_document(html, model)
    manual = inspect_document(pdf, model)
    if web["spec"] != manual["spec"]:
        raise ValueError(
            "HTML and PDF specifications disagree. Review source revisions."
        )
    pages = manual["pdf_pages"]
    candidate = Revision(
        spec=Server.model_validate(web["spec"]),
        published=date.fromisoformat(published),
        retrieved=date.fromisoformat(retrieved),
        html_sha256=web["sha256"],
        pdf_sha256=manual["sha256"],
        hardware_page=pages["gpu"][0],
        mechanical_page=pages["rack_u"][0],
        power_page=pages["power"][0],
    )
    existing = SERVERS.get(candidate.key)
    if existing is None:
        status = "new revision"
    elif existing.model_copy(update={"retrieved": candidate.retrieved}) == candidate:
        status = "matches pinned revision"
    else:
        status = "conflict with pinned revision"
    return dict(
        status=status,
        candidate=candidate.model_dump(mode="json"),
        id=candidate.key,
        compared_to=web["compared_to"],
        changes=web["changes"],
    )
