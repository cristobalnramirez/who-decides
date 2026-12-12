#!/usr/bin/env python3
"""Collect Port of Brownsville (Brownsville Navigation District) board
meetings from the Commission page: date, agenda PDF, minutes PDF and the
YouTube video the Port embeds. Writes data/sources/port.json.

This is the "bot that pastes links". It reads one page. It does not read
YouTube (YouTube's robots.txt disallows its feeds and captions) and it does
not summarize anything: decisions are added by hand in data/manual.yaml from
the official minutes.

Same rules as the FERC fetcher: robots.txt, descriptive User-Agent, 2-second
spacing, every event needs_review: true, and a failed run keeps the old file.

MANUAL-ONLY. The Port's site answered every scheduled request from GitHub
with 403 Forbidden (Dec 2-12, 2026), so the daily workflow no longer runs
this. Save the Commission page from a browser and parse the saved copy:

    python scripts/fetch_port.py --html port-commission-YYYY-MM-DD.html \
        --captured-at YYYY-MM-DDTHH:MM:SSZ

Running it without --html still fetches the live page politely. Use that
only if the Port says automated reads are fine.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polite import Polite, report_failure  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "sources" / "port.json"
HOST = "https://www.portofbrownsville.com"
PORT_DELAY = 10.0  # seconds; gentler than the 2 s minimum because the site rate-limits
PAGE = HOST + "/commission/"

HOW_EN = ("Public comment (\"Public Audience\") comes near the start of the meeting. "
          "The agenda explains how to sign up to speak.")
HOW_ES = ("El comentario público (\"Public Audience\") es al inicio de la reunión. "
          "La agenda explica cómo inscribirse para hablar.")


def parse_date(label: str) -> str | None:
    """'10-20-2026', '10-7-26', 'Amended Agenda 10-07-26' -> ISO date (US month-day order)."""
    m = re.search(r"\b(\d{1,2})-(\d{1,2})-(\d{2}|\d{4})\b", label)
    if not m:
        return None
    month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year < 100:
        year += 2000
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def filename_date(url: str | None) -> str | None:
    """Dates embedded in upload names: '2026-10-20-...' or '10.7.26-...'."""
    if not url:
        return None
    name = url.rsplit("/", 1)[-1]
    m = re.match(r"(\d{4})[-.](\d{1,2})[-.](\d{1,2})", name)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"(\d{1,2})[-.](\d{1,2})[-.](\d{2,4})", name)
        if not m:
            return None
        mo, d, y = map(int, m.groups())
        y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


def absolute(url: str) -> str:
    url = html.unescape(url)
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return HOST + url
    return url


def parse_page(page: str) -> tuple[list[dict], list[str]]:
    """Return (meetings, warnings). One meeting per date; amended agendas merged."""
    videos = {
        mid: absolute(src)
        for mid, src in re.findall(
            r'id="(agenda_youtube_link_\d+)".*?<iframe[^>]+src="([^"]+)"', page, re.S)
    }
    by_date: dict[str, dict] = {}
    warnings: list[str] = []
    # Each meeting starts with <div class="agenda">; the first match of each field
    # inside a chunk belongs to that meeting.
    for block in (chunk[:4000] for chunk in page.split('<div class="agenda">')[1:]):
        label_m = re.search(r'<span class="agenda-date">(.*?)</span>', block, re.S)
        if not label_m:
            continue
        label = html.unescape(re.sub(r"<[^>]+>", "", label_m.group(1))).strip()
        agenda = re.search(r'class="agenda-pdf">.*?<a href="([^"]+)"', block, re.S)
        minutes = re.search(r'class="minutes-pdf">.*?<a href="([^"]+)"', block, re.S)
        vid_ref = re.search(r'data-open="(agenda_youtube_link_\d+)"', block)
        agenda_url = absolute(agenda.group(1)) if agenda else None
        minutes_url = absolute(minutes.group(1)) if minutes else None
        video_url = videos.get(vid_ref.group(1)) if vid_ref else None
        if video_url and "/embed/" in video_url:
            video_id = video_url.split("/embed/")[1].split("?")[0]
            video_url = f"https://www.youtube.com/watch?v={video_id}"

        iso = parse_date(label)
        if not iso:
            warnings.append(f'Could not read a date from "{label}"; skipped.')
            continue
        fdate = filename_date(agenda_url)
        note = f'Commission page label: "{label}".'
        if fdate and fdate != iso:
            note += f" Agenda file name suggests {fdate}; check which is right."
        m = by_date.setdefault(iso, {"date": iso, "labels": [], "agenda": None, "agenda_original": None,
                                     "minutes": None, "video": None, "notes": []})
        m["labels"].append(label)
        m["notes"].append(note)
        if "amend" in label.lower():
            m["agenda_original"] = m["agenda"] if m["agenda"] and m["agenda"] != agenda_url else m["agenda_original"]
            m["agenda"] = agenda_url or m["agenda"]
        elif not m["agenda"]:
            m["agenda"] = agenda_url
        else:
            m["agenda_original"] = m["agenda_original"] or agenda_url
        m["minutes"] = m["minutes"] or minutes_url
        m["video"] = m["video"] or video_url
    return sorted(by_date.values(), key=lambda m: m["date"]), warnings


def to_events(meetings: list[dict], today: str) -> list[dict]:
    events = []
    for m in meetings:
        links = {k: v for k, v in (("agenda", m["agenda"]), ("minutes", m["minutes"]), ("video", m["video"])) if v}
        if m["agenda_original"]:
            links["agenda_original"] = m["agenda_original"]
        events.append({
            "id": f"port-board-{m['date']}",
            "body": "port_brownsville",
            "docket_or_item": "Regular Board Meeting",
            "title_en": "Port of Brownsville board meeting",
            "title_es": "Reunión de la junta del Puerto de Brownsville",
            "event_type": "meeting",
            "start_date": m["date"],
            "deadline_date": None,
            "how_to_participate_en": HOW_EN,
            "how_to_participate_es": HOW_ES,
            "source_url": m["agenda"] or PAGE,
            "retrieved_at": today,
            "needs_review": True,
            "links": links,
            "actions": ([{
                "kind": "speak",
                "label_en": "How to speak at this meeting (agenda)",
                "label_es": "Cómo hablar en esta reunión (agenda)",
                "note_en": "The agenda explains how to sign up for Public Audience.",
                "note_es": "La agenda explica cómo inscribirse para el comentario público.",
                "url": m["agenda"],
            }] if m["agenda"] else []),
            "notes": " ".join(m["notes"]),
        })
    return events


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", type=Path, help="parse a saved copy of the Commission page instead of fetching")
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--captured-at", help="when the saved copy was taken (ISO date-time); used as fetched_at")
    args = ap.parse_args()
    try:
        page = args.html.read_text(encoding="utf-8") if args.html else Polite(HOST, min_delay=PORT_DELAY).get(PAGE)
        meetings, warnings = parse_page(page)
        if not meetings:
            raise RuntimeError("no meetings found; the page layout may have changed")
    except Exception as exc:
        report_failure("Port", exc)
        sys.exit(1)
    result = {
        "source": "Port of Brownsville Commission page" + (f" (saved copy: {args.html.name})" if args.html else ""),
        "fetched_at": args.captured_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "warnings": warnings,
        "events": to_events(meetings, args.today),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Port: {len(meetings)} meetings, {len(warnings)} warnings -> {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
