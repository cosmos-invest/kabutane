#!/usr/bin/env python3
"""Fetch JPX issue-level margin balances and store compact per-prefix shards.

Daily reports since 2026-09-28 are indexed on
https://www.jpx.co.jp/markets/statistics-equities/margin/01.html.
Retain weekly history and assess consecutive weeks in the screening stage.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import datetime as dt
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

JPX_PAGE = "https://www.jpx.co.jp/markets/statistics-equities/margin/01.html"
USER_AGENT = "kabutane-margin-balance/1.0 (+https://github.com/cosmos-invest/kabutane)"
PDF_NAME_RE = re.compile(r"(?:syumatsu(?P<date>\d{8})\d*|(?P<daily_date>\d{8})_mtall)\.pdf", re.IGNORECASE)
ROW_RE = re.compile(
    r"(?P<code>[0-9A-Z]{4,5})\s+(?P<isin>[A-Z]{2}[A-Z0-9]{10})\s+(?P<tail>.+)$"
)
NUMBER_RE = re.compile(r"(?P<negative>▲\s*)?(?P<number>\d[\d,]*)")
MIN_RECORDS_PER_REPORT = 1000
HISTORY_LIMIT = 260
JST = dt.timezone(dt.timedelta(hours=9))


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.hrefs.append(href)


def fetch_bytes(url: str, timeout: int = 45) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "ja,en;q=0.8"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed trusted source
        return response.read()


def discover_recent_pdfs(page_html: str, base_url: str = JPX_PAGE) -> list[tuple[str, str]]:
    parser = LinkParser()
    parser.feed(page_html)
    found: dict[str, str] = {}
    for href in parser.hrefs:
        absolute = urljoin(base_url, href)
        filename = Path(urlparse(absolute).path).name
        match = PDF_NAME_RE.search(filename)
        if not match:
            continue
        date = dt.datetime.strptime((match.group("date") or match.group("daily_date")), "%Y%m%d").date().isoformat()
        found[date] = absolute
    return sorted(found.items())


def recent_friday_pdf_candidates(
    listed: list[tuple[str, str]],
    *,
    today: dt.date | None = None,
    limit: int = 8,
) -> list[tuple[str, str]]:
    """Build a tiny fallback set when JPX's listing page lags behind its PDFs.

    The official issue-level weekend balance is normally published on the second
    business day after the Friday snapshot. We deliberately wait until Tuesday
    before probing a candidate. Japanese holidays can delay publication further;
    a missing guessed URL is simply ignored and the Tue-Thu schedule tries again.

    The URL is inferred only from the most recent *listed* JPX PDF and only for
    later Fridays, so this never crawls historical or future dates broadly.
    """
    if not listed or limit <= 0:
        return []

    parsed_listed: list[tuple[dt.date, str]] = []
    for raw_date, url in listed:
        try:
            parsed_listed.append((dt.date.fromisoformat(raw_date), url))
        except ValueError:
            continue
    if not parsed_listed:
        return []

    latest_date, latest_url = max(parsed_listed, key=lambda item: item[0])
    current = today or dt.datetime.now(JST).date()
    if current <= latest_date:
        return []

    parsed_url = urlparse(latest_url)
    latest_filename = Path(parsed_url.path).name
    if not latest_filename.lower().startswith("syumatsu") or not PDF_NAME_RE.search(latest_filename):
        return []

    start = latest_date + dt.timedelta(days=1)
    first_friday = start + dt.timedelta(days=(4 - start.weekday()) % 7)
    candidates: list[tuple[str, str]] = []
    friday = first_friday
    while friday <= current:
        normal_publication_date = friday + dt.timedelta(days=4)
        if normal_publication_date <= current:
            filename = f"syumatsu{friday:%Y%m%d}00.pdf"
            path = str(Path(parsed_url.path).with_name(filename))
            candidates.append((friday.isoformat(), parsed_url._replace(path=path).geturl()))
        friday += dt.timedelta(days=7)
    return candidates[-limit:]


def normalize_code(raw: str) -> str:
    code = raw.strip().upper()
    if len(code) == 5 and code.endswith("0"):
        return code[:-1]
    return code


def parse_number(token: re.Match[str]) -> int:
    value = int(token.group("number").replace(",", ""))
    return -value if token.group("negative") else value


# Daily format separates share quantities from yen values and inserts ratios.
DAILY_ROW_RE = re.compile(r"(?P<code>[0-9A-Z]{4,5})\s+(?P<isin>[A-Z]{2}[A-Z0-9]{10})\s+株数\s*(?:Shs\.)?\s*(?P<tail>.+)$")
DAILY_TOTAL_RE = re.compile(r"^\s*(?P<sell>\d[\d,]*)\s+(?P<sell_change>▲?\s*\d[\d,]*)\s+(?:\d+(?:\.\d+)?\s*%|\*|[-－―])\s+(?P<buy>\d[\d,]*)\s+(?P<buy_change>▲?\s*\d[\d,]*)\s+(?:\d+(?:\.\d+)?\s*%|\*|[-－―])(?:\s|$)")

def parse_daily_report_text(text: str, report_date: str) -> dict:
    records = {}
    # In wrapped names the share row can lose its code. Match the ISIN
    # against the amount row, never taking quantities from that row.
    codes = {}
    for code, isin in re.findall(r"\b([0-9A-Z]{4,5})\s+([A-Z]{2}[A-Z0-9]{10})\s+金額", text):
        codes.setdefault(isin, set()).add(code)
    for line in text.splitlines():
        match = DAILY_ROW_RE.search(line)
        if not match:
            part = re.search(r"\b([A-Z]{2}[A-Z0-9]{10})\s+株数", line)
            if part and len(options := codes.get(part[1], set())) == 1:
                match = DAILY_ROW_RE.match(next(iter(options)) + " " + line[part.start():])
        if not match:
            continue
        total = DAILY_TOTAL_RE.match(match.group("tail"))
        if not total:
            continue
        code = normalize_code(match.group("code"))
        if not re.fullmatch(r"[0-9A-Z]{4}", code):
            continue
        sell, sell_change, buy, buy_change = [
            int(re.sub(r"\s+", "", total.group(k)).replace(",", "").replace("▲", "-"))
            for k in ("sell", "sell_change", "buy", "buy_change")
        ]
        records[code] = {"date": report_date, "sell_balance": sell, "sell_change": sell_change,
                         "buy_balance": buy, "buy_change": buy_change,
                         "ratio": round(buy / sell, 2) if sell > 0 else None, "frequency": "daily"}
    return records

def parse_report_text(text: str, report_date: str) -> dict[str, dict[str, int | float | str | None]]:
    if report_date >= "2026-09-28":
        return parse_daily_report_text(text, report_date)
    records: dict[str, dict[str, int | float | str | None]] = {}
    for line in text.splitlines():
        match = ROW_RE.search(line)
        if not match:
            continue
        values = [parse_number(item) for item in NUMBER_RE.finditer(match.group("tail"))]
        if len(values) < 4:
            continue
        sell_balance, sell_change, buy_balance, buy_change = values[:4]
        if sell_balance < 0 or buy_balance < 0:
            continue
        code = normalize_code(match.group("code"))
        if not re.fullmatch(r"[0-9A-Z]{4}", code):
            continue
        ratio = round(buy_balance / sell_balance, 2) if sell_balance > 0 else None
        records[code] = {
            "date": report_date,
            "sell_balance": sell_balance,
            "sell_change": sell_change,
            "buy_balance": buy_balance,
            "buy_change": buy_change,
            "ratio": ratio,
        }
    return records


def pdf_to_text(pdf_bytes: bytes) -> str:
    with tempfile.TemporaryDirectory(prefix="kabutane-margin-") as temp_dir:
        pdf_path = Path(temp_dir) / "report.pdf"
        txt_path = Path(temp_dir) / "report.txt"
        pdf_path.write_bytes(pdf_bytes)
        result = subprocess.run(
            ["pdftotext", "-layout", str(pdf_path), str(txt_path)],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"pdftotext failed: {result.stderr.strip()}")
        return txt_path.read_text(encoding="utf-8", errors="replace")


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def merge_history(existing: Iterable[dict], incoming: Iterable[dict]) -> list[dict]:
    by_date: dict[str, dict] = {}
    for record in [*existing, *incoming]:
        date = str(record.get("date") or "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            by_date[date] = record
    ordered = [by_date[key] for key in sorted(by_date)]
    return ordered[-HISTORY_LIMIT:]


def without_generated_at(payload) -> dict:
    if not isinstance(payload, dict):
        return {}
    return {key: value for key, value in payload.items() if key != "generated_at"}


def write_if_meaningfully_changed(path: Path, payload: dict, generated_at: str, *, compact: bool = False) -> bool:
    """Write only when data/metadata other than generated_at changed.

    The scheduled workflow checks Tue-Thu to tolerate Japanese holidays. Without
    this guard, the timestamp alone would create duplicate commits for the same
    JPX report.
    """
    existing = load_json(path, {})
    if without_generated_at(existing) == payload:
        return False
    final_payload = {**payload, "generated_at": generated_at}
    if compact:
        text = json.dumps(final_payload, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(final_payload, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")
    return True


def write_shards(
    snapshots: list[tuple[str, str, dict[str, dict[str, int | float | str | None]]]],
    output_dir: Path,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    previous = output_dir / "latest.json"
    old_index = json.loads(previous.read_text(encoding="utf-8")) if previous.exists() else {}
    if not snapshots or max(day for day, _, _ in snapshots) < (old_index.get("latest_date") or ""):
        raise ValueError("Refusing to roll back the latest JPX report")
    reports = {item["date"]: item for item in old_index.get("reports", [])}
    touched: dict[str, dict[str, list[dict]]] = {}


    for report_date, source_url, records in snapshots:
        dt.date.fromisoformat(report_date)
        if not records or any(row.get("date") != report_date for row in records.values()):
            raise ValueError(f"Invalid JPX report: {report_date}")
        reports[report_date] = {"date": report_date, "url": source_url, "issues": len(records)}
        for code, record in records.items():
            prefix = code[:2]
            touched.setdefault(prefix, {}).setdefault(code, []).append(record)

    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    daily = any(url.lower().endswith("_mtall.pdf") for _, url, _ in snapshots)
    frequency = "daily" if daily else "weekly"
    total_codes: set[str] = set()
    changed_files = 0
    # Replace complete reissued reports as a unit, including removed codes.
    refreshed = {day for day, _, rows in snapshots if len(rows) >= 3000}
    for prefix, incoming_by_code in touched.items():
        path = output_dir / f"{prefix}.json"
        existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        existing_records = existing.get("records") if isinstance(existing, dict) else {}
        if not isinstance(existing_records, dict):
            existing_records = {}
        merged_records: dict[str, list[dict]] = {}
        for code in set(existing_records) | set(incoming_by_code):
            prior = (row for row in existing_records.get(code, []) if row["date"] not in refreshed)
            merged = merge_history(prior, incoming_by_code.get(code, []))
            if merged:
                merged_records[code] = merged
                total_codes.add(code)
        payload = {
            "schema_version": 1,
            "source": "JPX 銘柄別信用取引残高",
            "source_url": JPX_PAGE,
            "frequency": frequency,
            "records": dict(sorted(merged_records.items())),
        }
        if write_if_meaningfully_changed(path, payload, generated_at, compact=True):
            changed_files += 1

    latest_date = max((item[0] for item in snapshots), default=None)
    index = {
        "schema_version": 1,
        "ready": True,
        "source": "JPX 銘柄別信用取引残高",
        "source_url": JPX_PAGE,
        "frequency": frequency,
        "publication_note": "営業日16:00頃にJPX掲載（2026年9月28日以降は日次）" if daily else "週次公表",
        "latest_date": latest_date,
        "covered_codes": len(total_codes),
        "latest_report_codes": sum(len(records) for day, _, records in snapshots if day == latest_date),
        "reports": [reports[day] for day in sorted(reports)],
    }
    if write_if_meaningfully_changed(output_dir / "latest.json", index, generated_at):
        changed_files += 1
    index["changed_files"] = changed_files
    return index


def archive_reports(snapshots, directory: Path) -> None:
    """Retain each validated edition beyond the browser's 260-point window."""
    for day, url, records in snapshots:
        date = dt.date.fromisoformat(day)
        if not records or any(row.get("date") != day for row in records.values()):
            raise ValueError(f"Invalid archive date: {day}")
        payload = {"date": day, "source_url": url, "records": records}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        digest = hashlib.sha256(raw).hexdigest()[:16]
        path = directory / str(date.year) / f"{day}-{digest}.json.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(gzip.compress(raw, mtime=0))
        if gzip.decompress(path.read_bytes()) != raw:
            raise ValueError(f"Archive verification failed: {day}")


def collect(output_dir: Path, archive_dir: Path | None = None) -> dict:
    page_html = fetch_bytes(JPX_PAGE).decode("utf-8", errors="replace")
    listed = discover_recent_pdfs(page_html)
    if not listed:
        raise RuntimeError("JPX issue-level margin PDFs were not found on the source page")

    pdfs_by_date = dict(listed)
    prefetched: dict[str, bytes] = {}
    # Bounded Friday backfill; unavailable official files remain gaps.
    candidates = recent_friday_pdf_candidates(listed)
    latest_date, latest_url = listed[-1]
    if latest_url.lower().endswith("_mtall.pdf"):
        anchor = dt.date.fromisoformat(latest_date)
        friday = anchor - dt.timedelta(days=(anchor.weekday() - 4) % 7)
        for i in range(5):
            day = friday - dt.timedelta(days=7*i)
            if day.isoformat() >= "2026-09-28":
                candidates.append((day.isoformat(), latest_url.rsplit("/",1)[0]+f"/{day:%Y%m%d}_mtall.pdf"))
    for report_date, url in candidates:
        if report_date in pdfs_by_date:
            continue
        try:
            body = fetch_bytes(url, timeout=20)
        except HTTPError as error:
            if error.code not in {403, 404}:
                print(f"fallback probe failed {report_date}: HTTP {error.code}")
            continue
        except (URLError, TimeoutError, OSError) as error:
            print(f"fallback probe failed {report_date}: {error}")
            continue
        if not body.startswith(b"%PDF"):
            print(f"fallback probe ignored non-PDF response for {report_date}")
            continue
        pdfs_by_date[report_date] = url
        prefetched[url] = body
        print(f"fallback discovered JPX margin PDF: {report_date}")

    pdfs = sorted(pdfs_by_date.items())
    snapshots = []
    for report_date, url in pdfs:
        pdf_bytes = prefetched.pop(url, None) or fetch_bytes(url)
        text = pdf_to_text(pdf_bytes)
        if report_date >= "2026-09-28":
            dates = set(re.findall(r"(20[0-9]{2}/[01]?[0-9]/[0-3]?[0-9])\s*申込み現在", text))
            if {dt.datetime.strptime(d, "%Y/%m/%d").date().isoformat() for d in dates} != {report_date}:
                raise RuntimeError(f"Unexpected JPX report date: {report_date} {dates}")
        records = parse_report_text(text, report_date)
        if url.lower().endswith("_mtall.pdf") and len(records) < 3000:
            raise RuntimeError(f"Daily PDF coverage too low: {report_date} {len(records)}")
        if len(records) < MIN_RECORDS_PER_REPORT:
            raise RuntimeError(
                f"Parsed only {len(records)} issues from {report_date}; refusing to publish possibly corrupt data"
            )
        snapshots.append((report_date, url, records))
        print(f"{report_date}: {len(records):,} issues")

    index = write_shards(snapshots, output_dir)
    if archive_dir is not None:
        archive_reports(snapshots, archive_dir)
    print(
        f"latest={index['latest_date']} reports={len(index['reports'])} "
        f"covered_codes={index['covered_codes']:,} changed_files={index['changed_files']}"
    )
    return index


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="data/margin", type=Path)
    parser.add_argument("--archive-dir", type=Path)
    args = parser.parse_args()
    collect(args.output_dir, args.archive_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
