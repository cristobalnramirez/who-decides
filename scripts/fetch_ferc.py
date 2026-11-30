#!/usr/bin/env python3
"""Fetch FERC notices for the watched dockets from the Federal Register API
and write them as events to data/sources/ferc.json.

Which dockets: every FERC "watch" item in data/manual.yaml (its docket and
aliases). Add a watch item there and this fetcher picks it up.

Rules this script follows (from the project constraints):
- Reads robots.txt first and stops if any URL it needs is disallowed.
- Identifies itself with a descriptive User-Agent.
- Waits at least 2 seconds between requests to the same host.
- Never invents a date: every date comes from the notice text or API field,
  every fetched event is needs_review: true, and the sentence each date came
  from is kept in notes.
- Institutions only: keeps titles, docket numbers, dates and URLs. Skips
  "off-the-record communications" notices, which list individuals.
- If any request fails, exits with an error and leaves the previous
  ferc.json untouched.

Standard library only, except PyYAML (already used by the build) to read
manual.yaml.

Usage:  python scripts/fetch_ferc.py [--since YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polite import USER_AGENT, Polite  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MANUAL_PATH = ROOT / "data" / "manual.yaml"
OUT_PATH = ROOT / "data" / "sources" / "ferc.json"

HOST = "https://www.federalregister.gov"
API = HOST + "/api/v1/documents.json"
LOOKBACK_DAYS = 548  # about 18 months of notices
FIELDS = ["document_number", "title", "type", "publication_date", "html_url", "raw_text_url"]

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RE = re.compile(rf"\b({MONTHS})\s+(\d{{1,2}}),\s+(\d{{4}})\b")

SKIP_TITLE = re.compile(r"off-the-record communications", re.I)
SUNSHINE_TITLE = re.compile(r"^sunshine act", re.I)

FERC_HOW_EN = (
    "File through FERC Online (eComment or eFiling) and cite the docket number. "
    "Get email alerts for the docket with FERC eSubscription."
)
FERC_HOW_ES = (
    "Presente su participación en FERC Online (eComment o eFiling) y cite el número de "
    "expediente. Reciba alertas por correo con eSubscription de FERC."
)

# Official participation links (checked on ferc.gov, 2026-11-30).
ACT_COMMENT = {
    "kind": "comment",
    "label_en": "Comment online (eComment)", "label_es": "Comentar en línea (eComment)",
    "note_en": "No account needed; up to 10,000 characters. A comment does not make you an intervenor.",
    "note_es": "No necesita cuenta; hasta 10,000 caracteres. Comentar no lo convierte en parte interviniente.",
    "url": "https://ferconline.ferc.gov/QuickComment.aspx",
}
ACT_INTERVENE = {
    "kind": "intervene",
    "label_en": "How to intervene", "label_es": "Cómo intervenir",
    "note_en": "Intervenors can ask FERC for rehearing and appeal in court. Requires a FERC Online account and eFiling.",
    "note_es": "Las partes intervinientes pueden pedir a FERC una nueva audiencia y apelar en la corte. Requiere una cuenta de FERC Online y eFiling.",
    "url": "https://www.ferc.gov/how-intervene",
}
ACT_ALERTS = {
    "kind": "alerts",
    "label_en": "Get email alerts for this docket", "label_es": "Recibir alertas por correo de este expediente",
    "url": "https://www.ferc.gov/how-to-esubscribe",
}

# What kind of comment window a notice opens, from its title.
DEADLINE_KINDS = [
    (re.compile(r"notice of application", re.I),
     "Deadline to intervene or protest", "Fecha límite para intervenir o protestar"),
    (re.compile(r"scoping|notice of intent", re.I),
     "Scoping comments due", "Fecha límite para comentarios sobre el alcance"),
    (re.compile(r"availability of the draft", re.I),
     "Comments due on draft environmental review", "Fecha límite para comentar el borrador de la revisión ambiental"),
    (re.compile(r"extension of time", re.I),
     "Comments due on extension request", "Fecha límite para comentar la solicitud de prórroga"),
]
DEFAULT_KIND = ("Comment deadline", "Fecha límite para comentarios")

# Sentences that state a deadline. Matched only against single sentences.
DEADLINE_CUE = re.compile(
    r"comment date|on or before|will now close on|comments? (?:are |must be )?due|"
    r"intervention deadline|deadline for (?:filing|comments|interventions)",
    re.I,
)

# Known schedule milestones and their Spanish labels.
MILESTONES = [
    (re.compile(r"notice of availability of the final (?:supplemental )?(?:EIS|environmental impact statement)", re.I),
     "Final environmental impact statement due", "Se publica la declaración final de impacto ambiental"),
    (re.compile(r"notice of availability of the draft (?:supplemental )?(?:EIS|environmental impact statement)", re.I),
     "Draft environmental impact statement due", "Se publica el borrador de la declaración de impacto ambiental"),
    (re.compile(r"issuance of (?:the )?EA\b|environmental assessment", re.I),
     "Environmental assessment due", "Se publica la evaluación ambiental"),
    (re.compile(r"federal authorization decision deadline", re.I),
     "Deadline for other federal agencies' decisions", "Fecha límite para las decisiones de otras agencias federales"),
]


# --------------------------------------------------------------------------
# Inputs


def watched_dockets() -> dict[str, dict]:
    """base docket (e.g. CP26-532) -> {label, en, es} from FERC watch items."""
    data = yaml.safe_load(MANUAL_PATH.read_text(encoding="utf-8")) or {}
    out: dict[str, dict] = {}
    for ev in data.get("events") or []:
        if ev.get("body") != "ferc" or ev.get("event_type") != "watch":
            continue
        project_en = ev["title_en"].split(" — ")[0]
        project_es = ev["title_es"].split(" — ")[0]
        for docket in [ev["docket_or_item"], *(ev.get("aliases") or [])]:
            out[base(docket)] = {"label": ev["docket_or_item"], "en": project_en, "es": project_es,
                                 "projects": ev.get("projects") or []}
    return out


def base(docket: str) -> str:
    """CP16-454-000 -> CP16-454 (sub-dockets like -010 share the base)."""
    m = re.match(r"^([A-Z]{2}\d{2}-\d+)", docket.strip())
    if not m:
        raise ValueError(f"unrecognized docket format: {docket}")
    return m.group(1)


def query_url(docket_base: str, since: date) -> str:
    params = [
        ("conditions[agencies][]", "federal-energy-regulatory-commission"),
        ("conditions[term]", f'"{docket_base}"'),
        ("conditions[publication_date][gte]", since.isoformat()),
        ("order", "newest"),
        ("per_page", "100"),
    ] + [("fields[]", f) for f in FIELDS]
    return API + "?" + urllib.parse.urlencode(params)


# --------------------------------------------------------------------------
# Text handling


def plain_text(body: str) -> str:
    """raw_text_url can return plain text or HTML around a <pre>; return text."""
    if "<pre" in body.lower():
        m = re.search(r"<pre[^>]*>(.*?)</pre>", body, re.S | re.I)
        body = m.group(1) if m else body
        body = re.sub(r"<[^>]+>", "", body)
    return html.unescape(body)


def normalize(text: str) -> str:
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # rejoin words hyphenated at line ends
    return re.sub(r"\s+", " ", text).strip()


# Abbreviations whose period must not end a sentence ("5:00 p.m. Eastern Time").
ABBREV = re.compile(r"\b(a\.m|p\.m|No|Nos|U\.S|e\.g|i\.e|Inc|Co|St|Ste)\.", re.I)


def sentences(text: str) -> list[str]:
    protected = ABBREV.sub(lambda m: m.group(0).replace(".", "\x00"), text)
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z(])", protected)
    return [p.replace("\x00", ".").strip() for p in parts if p.strip()]


def deadline_dates(flat: str, title: str) -> dict[str, str]:
    """ISO date -> sentence, for dates that follow a deadline phrase in the same sentence.

    The notice's own title is removed first: titles like "...Establishing
    Intervention Deadline" run into the next sentence ("Take notice that on
    May 26, 2026...") and would otherwise turn a filing date into a deadline.
    """
    body = flat.replace(normalize(title), " ")
    hits: dict[str, str] = {}
    for s in sentences(body):
        for cue in DEADLINE_CUE.finditer(s):
            for m in DATE_RE.finditer(s, cue.end()):
                if m.start() - cue.end() <= 120:
                    hits.setdefault(to_iso(m), s)
    return hits


def schedule_milestones(flat: str) -> list[tuple[str, str, str, str]]:
    """(iso date, en label, es label, source text) from 'Schedule for Environmental Review' tables.

    Only rows whose own label starts with "Issuance of" or names the decision
    deadline count; prose that merely mentions a future schedule is ignored.
    """
    found: dict[str, tuple[str, str, str, str]] = {}
    for sec in re.finditer(r"Schedule for (?:the )?Environmental Review", flat, re.I):
        block = flat[sec.end():sec.end() + 1500]
        prev_end = 0
        for m in DATE_RE.finditer(block):
            between = block[prev_end:m.start()]
            prev_end = m.end()
            label = re.split(r"(?<=[.;])\s+", between)[-1]
            label = re.sub(r"\\\d+\\|\[\[Page \d+\]\]|-{2,}|[—–]", " ", label)
            label = re.sub(r"\s+", " ", label).strip(" -:")
            if len(label) > 120 or not re.match(r"(issuance of|\d+-day federal authorization decision deadline)", label, re.I):
                continue
            for rx, en, es in MILESTONES:
                if rx.search(label):
                    found.setdefault(to_iso(m) + en, (to_iso(m), en, es, f"{label} {m.group(0)}"))
                    break
    return list(found.values())


def scrub(text: str) -> str:
    """Drop email addresses before anything is stored in notes."""
    return re.sub(r"\S+@\S+", "[email removed]", text)


def to_iso(m: re.Match) -> str:
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y").date().isoformat()


def header_dockets(text: str, watched: dict[str, dict]) -> list[str]:
    """Watched dockets named in the notice's bracketed docket line near the top,
    e.g. "[Docket No. CP26-532-000]" or "[CP26-532-000; PF26-3-000]". Only that
    line counts: the opening paragraph often cites older dockets in passing."""
    m = re.search(r"\[((?:Docket Nos?\.?\s*)?[A-Z]{2}\d{2}-\d+[^\]]*)\]", text[:2500])
    return body_dockets(m.group(1), watched) if m else []


def body_dockets(text: str, watched: dict[str, dict]) -> list[str]:
    # "-?" tolerates typos seen in real notices, e.g. "CP20-481000".
    return [b for b in watched if re.search(rf"\b{re.escape(b)}(-?\d{{3}})?\b", text)]


# --------------------------------------------------------------------------
# Turning one notice into events


def deadline_actions(title: str) -> list[dict]:
    """Intervention deadlines get both routes; other comment windows get eComment."""
    if re.search(r"notice of application", title, re.I):
        return [ACT_COMMENT, ACT_INTERVENE, ACT_ALERTS]
    return [ACT_COMMENT, ACT_ALERTS]


def events_for(doc: dict, text: str, watched: dict[str, dict], today: str) -> list[dict]:
    title = doc["title"]
    if SKIP_TITLE.search(title):
        return []
    sunshine = bool(SUNSHINE_TITLE.search(title))
    flat = normalize(text)
    matched = body_dockets(flat, watched) if sunshine else header_dockets(flat, watched)
    if not matched:
        return []  # docket only cited in passing (e.g. a rulemaking footnote)

    labels = sorted({watched[b]["label"] for b in matched})
    projects_en = " / ".join(sorted({watched[b]["en"] for b in matched}))
    projects_es = " / ".join(sorted({watched[b]["es"] for b in matched}))
    docnum = doc["document_number"]
    origin = f'FR {docnum}, published {doc["publication_date"]}: "{title}".'
    common = {
        "body": "ferc",
        "docket_or_item": ", ".join(labels),
        "how_to_participate_en": f"{FERC_HOW_EN} Docket: {', '.join(labels)}.",
        "how_to_participate_es": f"{FERC_HOW_ES} Expediente: {', '.join(labels)}.",
        "source_url": doc["html_url"],
        "retrieved_at": today,
        "needs_review": True,
        "projects": sorted({p for b in matched for p in watched[b]["projects"]}),
        "actions": [ACT_ALERTS],
    }
    events: list[dict] = []

    # 1. Commission open meetings that list a watched docket -> vote
    if sunshine:
        m = re.search(rf"(?:TIME AND DATE|DATE AND TIME):?\s*(?:\w+day,\s*)?({MONTHS})\s+(\d{{1,2}}),\s+(\d{{4}})", flat)
        if m:
            events.append({
                **common,
                "id": f"ferc-{docnum}-meeting",
                "title_en": f"FERC open meeting may act on {projects_en}",
                "title_es": f"Reunión pública de FERC podría decidir sobre {projects_es}",
                "event_type": "vote",
                "start_date": to_iso(m),
                "deadline_date": None,
                "notes": f'{origin} Date from: "{m.group(0)[:200]}"',
            })
        return events

    # 2. Comment / intervention deadlines
    hits = {d: scrub(s) for d, s in deadline_dates(flat, title).items()}
    kind_en, kind_es = next(((en, es) for rx, en, es in DEADLINE_KINDS if rx.search(title)), DEFAULT_KIND)
    if len(hits) == 1:
        (iso, sentence), = hits.items()
        events.append({
            **common,
            "id": f"ferc-{docnum}-deadline",
            "title_en": f"{kind_en}: {projects_en}",
            "title_es": f"{kind_es}: {projects_es}",
            "event_type": "comment_deadline",
            "start_date": doc["publication_date"],
            "deadline_date": iso,
            "actions": deadline_actions(title),
            "notes": f'{origin} Deadline from: "{sentence[:300]}"',
        })
    elif len(hits) > 1:
        # Several different dates in deadline sentences: don't pick one.
        listed = " | ".join(f'{d}: "{s[:160]}"' for d, s in sorted(hits.items()))
        events.append({
            **common,
            "id": f"ferc-{docnum}-deadline",
            "title_en": f"{kind_en} (date needs checking): {projects_en}",
            "title_es": f"{kind_es} (fecha por verificar): {projects_es}",
            "event_type": "filing",
            "start_date": doc["publication_date"],
            "deadline_date": None,
            "notes": f"{origin} More than one possible deadline; none chosen. {listed}",
        })

    # 3. Schedule for environmental review -> milestone events
    for iso, en, es, src in schedule_milestones(flat):
        slug = re.sub(r"[^a-z]+", "-", en.lower()).strip("-")[:40]
        events.append({
            **common,
            "id": f"ferc-{docnum}-{slug}",
            "title_en": f"{en}: {projects_en}",
            "title_es": f"{es}: {projects_es}",
            "event_type": "filing",
            "start_date": iso,
            "deadline_date": None,
            "notes": f'{origin} From the schedule: "{scrub(src)}"',
        })

    # 4. Always record that the notice was published (history; past-dated)
    events.append({
        **common,
        "id": f"ferc-{docnum}",
        "title_en": f"FERC notice published: {projects_en}",
        "title_es": f"FERC publicó un aviso: {projects_es}",
        "event_type": "filing",
        "start_date": doc["publication_date"],
        "deadline_date": None,
        "notes": origin,
    })
    return events


# --------------------------------------------------------------------------


def run(net, since: date, today: str) -> dict:
    watched = watched_dockets()
    docs: dict[str, dict] = {}
    for b in sorted(watched):
        data = json.loads(net.get(query_url(b, since)))
        for doc in data.get("results") or []:
            docs.setdefault(doc["document_number"], doc)
    events: list[dict] = []
    skipped: list[str] = []
    for docnum in sorted(docs):
        doc = docs[docnum]
        if SKIP_TITLE.search(doc["title"]):
            skipped.append(f"{docnum} (off-the-record list)")
            continue
        text = plain_text(net.get(doc["raw_text_url"]))
        evs = events_for(doc, text, watched, today)
        if not evs:
            skipped.append(f"{docnum} (watched docket not in header)")
        events.extend(evs)
    return {
        "source": "Federal Register API (FERC notices for watched dockets)",
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "since": since.isoformat(),
        "documents_seen": len(docs),
        "skipped": skipped,
        "events": events,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=date.fromisoformat,
                    default=date.today() - timedelta(days=LOOKBACK_DAYS))
    args = ap.parse_args()
    today = date.today().isoformat()
    try:
        result = run(Polite(HOST), args.since, today)
    except Exception as exc:  # leave the last good file in place
        print(f"FERC fetch failed, previous data kept: {exc}", file=sys.stderr)
        sys.exit(1)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"FERC: {result['documents_seen']} notices seen, {len(result['events'])} events, "
          f"{len(result['skipped'])} skipped -> {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
