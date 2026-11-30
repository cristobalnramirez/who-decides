#!/usr/bin/env python3
"""Merge all event sources into data/events.json, docs/events.json and the
two subscribable calendars (docs/calendar.ics in English, docs/calendario.ics
in Spanish).

Sources:
  data/sources/*.json  — written by fetchers (Phase 3+). Each file is either a
                         list of events or {"events": [...]}.
  data/manual.yaml     — hand-edited entries. Same id = manual wins.

Every event is validated against schema/event.schema.json. Any invalid event
stops the build, so bad data never reaches the published page.

Usage:  python scripts/build.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml  # PyYAML: reads data/manual.yaml
from jsonschema import Draft202012Validator  # validates every event

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "event.schema.json"
MANUAL_PATH = ROOT / "data" / "manual.yaml"
BODIES_PATH = ROOT / "data" / "bodies.yaml"
SOURCES_DIR = ROOT / "data" / "sources"
OUT_DATA = ROOT / "data" / "events.json"
OUT_DOCS = ROOT / "docs" / "events.json"
OUT_ICS_EN = ROOT / "docs" / "calendar.ics"
OUT_ICS_ES = ROOT / "docs" / "calendario.ics"

BODY_NAMES = {
    "ferc": ("FERC", "FERC"),
    "tceq": ("TCEQ", "TCEQ"),
    "cameron_county": ("Cameron County", "Condado de Cameron"),
    "port_brownsville": ("Port of Brownsville", "Puerto de Brownsville"),
    "starbase": ("City of Starbase", "Ciudad de Starbase"),
    "tx_legislature": ("Texas Legislature", "Legislatura de Texas"),
}


# --------------------------------------------------------------------------
# Loading and merging


SOURCE_STATUS: dict[str, dict] = {}  # filled by load_sources(); written to events.json


def load_sources() -> list[dict]:
    events: list[dict] = []
    if SOURCES_DIR.exists():
        for path in sorted(SOURCES_DIR.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            items = data["events"] if isinstance(data, dict) else data
            if isinstance(data, dict):
                # fetchers keep the previous file when a run fails, so fetched_at
                # is the time of the last successful check
                SOURCE_STATUS[path.stem] = {
                    "checked_at": data.get("fetched_at"),
                    "name": data.get("source", path.stem),
                }
            for ev in items:
                ev.setdefault("_origin", path.name)
            events.extend(items)
    return events


def load_manual() -> list[dict]:
    if not MANUAL_PATH.exists():
        return []
    data = yaml.safe_load(MANUAL_PATH.read_text(encoding="utf-8")) or {}
    items = data.get("events") or []
    for ev in items:
        ev["_origin"] = MANUAL_PATH.name
        # YAML may parse unquoted dates into date objects; keep them as text.
        for key in ("start_date", "deadline_date", "retrieved_at"):
            if isinstance(ev.get(key), (date, datetime)):
                ev[key] = ev[key].isoformat()
    return items


def load_bodies() -> dict:
    """Who decides each body (the distance-from-your-vote chain). Checked here
    because it isn't covered by the event schema."""
    if not BODIES_PATH.exists():
        return {}
    data = (yaml.safe_load(BODIES_PATH.read_text(encoding="utf-8")) or {}).get("bodies") or {}
    problems = []
    for key, b in data.items():
        if key not in BODY_NAMES:
            problems.append(f"  bodies.yaml: unknown body {key}")
            continue
        for field in ("steps", "electorate_en", "electorate_es", "chain", "deciders_en", "deciders_es", "citations"):
            if field not in b:
                problems.append(f"  bodies.yaml {key}: missing {field}")
        for link in b.get("chain") or []:
            if not (link.get("en") and link.get("es")):
                problems.append(f"  bodies.yaml {key}: chain link needs en and es")
        for c in b.get("citations") or []:
            if not str(c.get("url", "")).startswith("https://") or not c.get("label"):
                problems.append(f"  bodies.yaml {key}: citation needs a label and an https url")
        if not b.get("citations"):
            problems.append(f"  bodies.yaml {key}: at least one citation required")
        b.setdefault("needs_review", True)
    if problems:
        print("Build stopped: invalid bodies.yaml\n" + "\n".join(problems), file=sys.stderr)
        sys.exit(1)
    return data


def merge(fetched: list[dict], manual: list[dict]) -> list[dict]:
    """Manual entries replace fetched ones with the same id. A manual entry
    with `patch: true` instead adds its fields to the fetched event (e.g.
    decisions for a meeting the Port bot found), so the bot can keep updating
    links like the minutes PDF."""
    by_id: dict[str, dict] = {}
    for ev in fetched:
        by_id[ev["id"]] = ev
    for ev in manual:
        if ev.get("patch"):
            base_ev = by_id.get(ev["id"])
            if base_ev is None:
                print(f"Build stopped: patch for unknown id {ev['id']}", file=sys.stderr)
                sys.exit(1)
            merged = {**base_ev, **{k: v for k, v in ev.items() if k != "patch"}}
            merged["_origin"] = f"{base_ev.get('_origin')} + {MANUAL_PATH.name}"
            by_id[ev["id"]] = merged
        else:
            by_id[ev["id"]] = ev  # manual overrides fetched
    return list(by_id.values())


def validate(events: list[dict]) -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    problems = []
    for ev in events:
        clean = {k: v for k, v in ev.items() if not k.startswith("_")}
        for err in validator.iter_errors(clean):
            where = "/".join(str(p) for p in err.path) or "(event)"
            problems.append(f"  {ev.get('id', '?')} [{ev.get('_origin')}] {where}: {err.message}")
    ids = [ev.get("id") for ev in events]
    dupes = {i for i in ids if ids.count(i) > 1}
    for d in dupes:
        problems.append(f"  duplicate id after merge: {d}")
    if problems:
        print("Build stopped: invalid events\n" + "\n".join(problems), file=sys.stderr)
        sys.exit(1)


# --------------------------------------------------------------------------
# Dates


def parse_when(value: str) -> tuple[date | datetime, bool]:
    """Return (value, is_all_day)."""
    if "T" in value:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError(f"date-time without UTC offset: {value}")
        return dt, False
    return date.fromisoformat(value), True


def anchor(ev: dict) -> str | None:
    """The date people need to act by: the deadline if there is one."""
    return ev.get("deadline_date") or ev.get("start_date")


def sort_key(ev: dict):
    a = anchor(ev)
    if a is None:
        return (1, "", ev["docket_or_item"])
    when, all_day = parse_when(a)
    if all_day:
        when = datetime.combine(when, datetime.min.time(), tzinfo=timezone(timedelta(hours=-6)))
    return (0, when.astimezone(timezone.utc).isoformat(), ev["id"])


# --------------------------------------------------------------------------
# iCalendar (RFC 5545), written by hand to avoid another dependency


def ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def ics_fold(line: str) -> str:
    """Fold to 75 octets per line, never splitting a UTF-8 character."""
    out, current, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        limit = 75 if not out else 74  # continuation lines start with a space
        if size + n > limit:
            out.append(current)
            current, size = ch, n
        else:
            current += ch
            size += n
    out.append(current)
    return "\r\n ".join(out)


def ics_when(prop: str, value: date | datetime, all_day: bool) -> str:
    if all_day:
        return f"{prop};VALUE=DATE:{value.strftime('%Y%m%d')}"
    return f"{prop}:{value.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"


def build_ics(events: list[dict], lang: str, stamp: datetime, name_suffix: str = "") -> str:
    unverified = "[Unverified] " if lang == "en" else "[Sin verificar] "
    deadline_word = "Deadline" if lang == "en" else "Fecha límite"
    starts_word = "Starts" if lang == "en" else "Inicia"
    source_word = "Official source" if lang == "en" else "Fuente oficial"
    cal_name = "Who Decides — RGV" if lang == "en" else "¿Quién decide? — RGV"
    if name_suffix:
        cal_name += f" — {name_suffix}"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Who Decides//RGV decision windows//" + lang.upper(),
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:" + ics_escape(cal_name),
        "X-WR-TIMEZONE:America/Chicago",
    ]
    for ev in events:
        a = anchor(ev)
        if a is None or ev["event_type"] == "watch":
            continue
        when, all_day = parse_when(a)
        end = when + (timedelta(days=1) if all_day else timedelta(hours=1))
        title = ev[f"title_{lang}"]
        if ev.get("deadline_date"):
            title = f"{deadline_word}: {title}"
        if ev["needs_review"]:
            title = unverified + title

        body_name = BODY_NAMES[ev["body"]][0 if lang == "en" else 1]
        desc_parts = [f"{body_name} · {ev['docket_or_item']}"]
        if ev.get("deadline_date") and ev.get("start_date"):
            desc_parts.append(f"{starts_word}: {ev['start_date']}")
        if ev[f"how_to_participate_{lang}"]:
            desc_parts.append(ev[f"how_to_participate_{lang}"])
        desc_parts.append(f"{source_word}: {ev['source_url']}")

        lines += [
            "BEGIN:VEVENT",
            f"UID:{ev['id']}@who-decides",
            "DTSTAMP:" + stamp.strftime("%Y%m%dT%H%M%SZ"),
            ics_when("DTSTART", when, all_day),
            ics_when("DTEND", end, all_day),
            "SUMMARY:" + ics_escape(title),
            "DESCRIPTION:" + ics_escape("\n\n".join(desc_parts)),
            "URL:" + ev["source_url"],
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(ics_fold(l) for l in lines) + "\r\n"


# --------------------------------------------------------------------------


def main() -> None:
    fetched = load_sources()
    manual = load_manual()
    events = merge(fetched, manual)
    validate(events)
    for ev in events:  # catch date strings the regex allows but the calendar can't read
        for key in ("start_date", "deadline_date"):
            if ev.get(key):
                parse_when(ev[key])

    events.sort(key=sort_key)
    stamp = datetime.now(timezone.utc).replace(microsecond=0)
    public = [{k: v for k, v in ev.items() if not k.startswith("_")} for ev in events]
    payload = {
        "generated_at": stamp.isoformat().replace("+00:00", "Z"),
        "sources": SOURCE_STATUS,
        "bodies": load_bodies(),
        "events": public,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(text, encoding="utf-8")
    OUT_DOCS.write_text(text, encoding="utf-8")
    # newline="" keeps the CRLF line endings RFC 5545 requires, on any OS
    with open(OUT_ICS_EN, "w", encoding="utf-8", newline="") as f:
        f.write(build_ics(events, "en", stamp))
    with open(OUT_ICS_ES, "w", encoding="utf-8", newline="") as f:
        f.write(build_ics(events, "es", stamp))

    # One feed per body (for people who follow a single agency), and one file
    # per event (the "Add to calendar" button). Old per-event files are removed
    # so deleted events don't linger.
    for body, (name_en, name_es) in BODY_NAMES.items():
        subset = [e for e in events if e["body"] == body]
        for lang, prefix, name in (("en", "calendar", name_en), ("es", "calendario", name_es)):
            with open(OUT_DOCS.parent / f"{prefix}-{body}.ics", "w", encoding="utf-8", newline="") as f:
                f.write(build_ics(subset, lang, stamp, name))
    ics_dir = OUT_DOCS.parent / "ics"
    for lang in ("en", "es"):
        d = ics_dir / lang
        d.mkdir(parents=True, exist_ok=True)
        keep = set()
        for e in events:
            if e["event_type"] == "watch" or not anchor(e):
                continue
            keep.add(f"{e['id']}.ics")
            with open(d / f"{e['id']}.ics", "w", encoding="utf-8", newline="") as f:
                f.write(build_ics([e], lang, stamp))
        for old in d.glob("*.ics"):
            if old.name not in keep:
                old.unlink()

    dated = sum(1 for e in events if e["event_type"] != "watch")
    print(
        f"Built {len(events)} events ({dated} dated, {len(events) - dated} watched) "
        f"from {len(fetched)} fetched + {len(manual)} manual."
    )


if __name__ == "__main__":
    main()
