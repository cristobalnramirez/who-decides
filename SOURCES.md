# SOURCES.md — Who Decides / ¿Quién decide?

Phase 1 source research. Retrieved 2026-10-27.

Rules applied: every claim below comes from a page fetched or a search result read on that date. Anything not confirmed from an official page is marked **UNVERIFIED**. robots.txt was read through a web fetcher (the build environment's shell cannot reach these hosts); where a host's robots.txt could not be retrieved, that is stated. No private individuals are named anywhere in this file.

---

## Summary table

| # | Body | Best official channel | Format | robots.txt | Update cadence | Rating |
|---|------|----------------------|--------|-----------|----------------|--------|
| 1 | FERC (LNG + pipeline dockets) | Federal Register API, filtered by docket string | JSON API (no key) | Permits `/api/` | Every federal business day | **automate** (dates need review) |
| 2 | TCEQ | Commission agenda page + eNotices search + county email alerts | HTML index, PDF agendas, search apps | Main site permits agenda/notice paths; app host not checked | Commission agendas roughly monthly; notices continuous | **semi-automate** |
| 3 | Cameron County Commissioners Court | County agendas page (WordPress) | HTML list → PDF agendas | Permits agendas + uploads | Tuesdays, weekly to biweekly | **semi-automate** |
| 4 | Port of Brownsville / BND | Commission page (portofbrownsville.com) | HTML list → PDF agendas, minutes, YouTube video | **Not retrievable**; host refused repeated automated fetches | Regular board meetings roughly every two weeks | **manual-only** until the Port confirms automated access is OK |
| 5 | City of Starbase | Commission meetings page + beach access page | HTML list → PDF/DOCX agendas and orders | No restrictions (sitemap only) | 2–4 meetings/month, frequent specials | **semi-automate** |
| 6 | Texas Legislature (90th R.S.) | TLO RSS + TLC dates PDF | RSS, HTML, PDF | RSS and committee pages permitted; `/BillLookup/` disallowed | Daily during session | **automate** (committee meetings) / **manual** (bills) |

**Most feasible single source for Phase 3: the Federal Register API for FERC docket notices.** Official, keyless JSON, robots-permitted, published every business day, and it directly covers the core targets (Rio Grande LNG, Train 6, Texas LNG).

---

## 1. FERC — Federal Energy Regulatory Commission

### Docket verification

Your three dockets are confirmed. Research turned up five more that matter.

| Docket | What it is | Status | Confirmed by |
|--------|-----------|--------|--------------|
| **CP16-454-000** | Rio Grande LNG terminal | VERIFIED — under construction | [FERC Brownsville Projects](https://www.ferc.gov/brownsville-projects) |
| **CP16-455-000** | Rio Bravo Pipeline (original certificate) | VERIFIED | [FERC Brownsville Projects](https://www.ferc.gov/brownsville-projects); FEIS and SEIS notices cite it alongside CP16-454 |
| **CP16-116-000** | Texas LNG terminal | VERIFIED — pre-construction | [FERC Brownsville Projects](https://www.ferc.gov/brownsville-projects) |
| **CP20-481-000** | Rio Bravo Pipeline (amendment) | VERIFIED — FERC's project page lists Rio Bravo under this docket | [FERC Brownsville Projects](https://www.ferc.gov/brownsville-projects) |
| **CP26-532-000** | **Rio Grande LNG Train 6** expansion (one train + marine jetty "berth 3") — the formal application, filed May 26, 2026 | VERIFIED — active | [FR 2026-11880](https://www.federalregister.gov/documents/2026/06/12/2026-11880/rio-grande-lng-train-6-llc-notice-of-application-and-establishing-intervention-deadline); [FR 2026-15695](https://www.federalregister.gov/documents/2026/08/03/2026-15695/rio-grande-lng-train-6-llc-notice-of-intent-to-prepare-an-environmental-impact-statement-for-the) |
| PF26-3-000 | Train 6 pre-filing | VERIFIED — **closed**; per FR 2026-11880 the proceeding moved to CP26-532-000 | Same as above |
| CP24-70-000 | Rio Grande LNG Trains 4 & 5 | VERIFIED (appears in FR document titles alongside CP16-454) | Federal Register API results (e.g., FR 2025-22118) |
| CP26-31-000 | Rio Grande LNG capacity amendment (Trains 1–5 entities) | VERIFIED | [FR 2026-16922 notice of schedule](https://public-inspection.federalregister.gov/2026-16922.pdf) |
| Trains 7–8 | — | **No FERC filing found.** The developer describes Trains 7–8 as in development during 2026; no pre-filing (PF) or CP docket located. | Developer press releases only |
| CP26-25-000 | — | **UNVERIFIED / likely a typo.** FR 2026-17848 (Train 6 rescheduled scoping) uses this number in its mailing instructions while its header says CP26-532-000. Do not track until confirmed in eLibrary. | [FR 2026-17848](https://www.federalregister.gov/documents/2026/09/01/2026-17848/rio-grande-lng-train-6-llc-notice-of-rescheduled-virtual-scoping-session-for-the-proposed-rio-grande) |

Note: Texas LNG's feed-gas line is a non-jurisdictional intrastate pipeline per FERC's 2019 authorization order, so it has no FERC docket; it would fall to state regulators.

### Known decision windows (from official notices)

| Date | Docket | Event | Source | Status |
|------|--------|-------|--------|--------|
| 2026-11-23 | CP26-31-000 | 90-day Federal Authorization Decision Deadline (other agencies' decisions) | FR 2026-16922 | upcoming |
| ~January 2027 | CP26-532-000 | Draft EIS for Train 6, followed by a **45-day comment period** | FR 2026-15695 (states draft EIS "in January 2027") | **needs_review** — month only, no day |
| 2027-06-25 | CP26-532-000 | Notice of Availability of Train 6 final EIS | FR 2026-15695 | upcoming |
| 2027-09-23 | CP26-532-000 | 90-day Federal Authorization Decision Deadline | FR 2026-15695 | upcoming |
| 2026-09-11 | CP26-532-000 | Scoping comment period closed (extended from Aug 31) | FR 2026-17848 | past — keep for history only |

FERC Commission votes appear as "Sunshine Act Meeting Notice" documents in the Federal Register, listing dockets on that month's open-meeting agenda (e.g., FR 2026-05171 listed CP16-454-009, CP16-455-006, CP20-481-003 and CP24-70-001). These map to `event_type: vote`.

### Channels

| Channel | URL | Format | robots.txt | Cadence | Use |
|---------|-----|--------|-----------|---------|-----|
| **Federal Register API** | `https://www.federalregister.gov/api/v1/documents.json` | JSON, no API key ([docs](https://www.federalregister.gov/developers/documentation/api/v1)) | **Permitted.** Disallows only `/documents/search`, `/articles/search`, `/public-inspection/search`, `/regulations/search`, `/documents/current`, `/my/`, `/auth/`. `/api/` is not listed. | Every federal business day | **Primary automated source** |
| FERC project page | https://www.ferc.gov/brownsville-projects | HTML | Permitted (ferc.gov disallows only admin/user/search paths) | Irregular | Manual reference; good bilingual-outreach context |
| FERC event pages | `ferc.gov/news-events/events/...` | HTML | Permitted | Per event | Semi-automate: scoping sessions, with dial-in details |
| eLibrary | https://elibrary.ferc.gov/eLibrary/search | Angular web app | **robots.txt not retrievable** (fetch failed) | Real time | **Manual only** — no documented public API; treat as off-limits for scraping |
| eSubscription | https://www.ferc.gov/how-to-esubscribe | Email to a registered account | n/a | Real time | Human workflow: someone on the team subscribes to each docket and adds items to `manual.yaml` |

**Tested:** a live API query for `"CP26-532"` returned 3 documents (2026-11880, 2026-15695, 2026-17848) with titles, dates and URLs.

**Caveats that shape the fetcher design:**
1. The API's `docket_ids` field is **not populated** for these FERC notices. Filter with `conditions[term]="<docket>"` plus `conditions[agencies][]=federal-energy-regulatory-commission`, not `conditions[docket_id]`.
2. `comments_close_on` is **empty** for FERC notices. Deadlines live in the body text ("on or before 5:00pm Eastern Time on August 31, 2026"). Any parsed date must be validated, and anything ambiguous goes in as `needs_review: true` with the raw sentence in `notes`.
3. FederalRegister.gov states it is not the official legal edition; each document links to the official govinfo.gov PDF. `source_url` should point to the federalregister.gov HTML page, with the govinfo PDF available as a secondary link if wanted.

**Rating: automate** (detection fully automatic; date extraction with human review).

---

## 2. TCEQ — Texas Commission on Environmental Quality

| Channel | URL | Format | robots.txt | Cadence |
|---------|-----|--------|-----------|---------|
| Commission agendas | https://www.tceq.texas.gov/agency/decisions/agendas/comm/comm_agendas.html | HTML index → PDF agendas (with links to backup documents); posted at least 8 days before a meeting | **Permitted** (`/agency/decisions/` not disallowed) | Next meetings listed: **2026-11-18, 2026-12-16, 2027-01-13** |
| Public notice search (eNotices) | https://www.tceq.texas.gov/goto/eNotices | Search application; filters by notice type, date mailed, program, county, region, ZIP; results can take over a minute | Redirect target host **not checked** | Continuous |
| Commissioners' Integrated Database (CID) | https://www.tceq.texas.gov/goto/cid | Search application by permit/ID number or applicant; shows Chief Clerk actions, filings, counts of comments and hearing requests — **no comment-deadline field** | Redirect target host **not checked** | Continuous |
| Pending air permit notices | https://www.tceq.texas.gov/permitting/air/airpermit-applications-notices | Links to NSR and Title V pending reports and notice pages; notices "in English and other languages as necessary" | Permitted (`/permitting/`, `/downloads/` not disallowed) | Page last modified 2026-10-21 |
| Bilingual pending-permit notice files | https://www.tceq.texas.gov/downloads/permitting/air/bilingual/pending-permit-notices | PDF directory | Permitted | Continuous |
| Email/text alerts | Linked from the pending-permits page; by permit number, county, or ZIP | Email | n/a | Real time |

TCEQ robots.txt (all agents) disallows only site-search paths and two unrelated pages.

Contested-case hearings are referred by the Commission to the State Office of Administrative Hearings; the window for an affected person to request one is set in each permit's notice, so it has to be read from the notice itself.

**No dataset or API** for public notices was found (search for a TCEQ open-data feed turned up only HTML pages).

**Recommended approach:** automate detection of Commission agenda PDFs (fixed index page, permitted, ~monthly), searching their text for Cameron County / the LNG companies / permit numbers, and flag hits as `needs_review`. Subscribe a team inbox to TCEQ's county alerts for Cameron County and enter comment periods by hand.

**Rating: semi-automate.**

---

## 3. Cameron County Commissioners Court

| Item | Detail |
|------|--------|
| URL | https://www.cameroncountytx.gov/commissioners-court-agendas/ |
| Format | WordPress page listing PDF agendas (some with supplemental agendas); filenames suggest some PDFs are scans. Also links a Dropbox "Public Agenda Packet," a live stream, and a public-comment registration form. Video index on a Granicus Swagit portal (`cameroncountytx.new.swagit.com`). |
| robots.txt | **Permitted.** Disallows only `/wp-content/uploads/wpforms/`. |
| Cadence | Regular meetings Tuesdays 9:30 a.m., weekly or biweekly; plus Elections Board and Health Care Funding District meetings. Most recent listed: regular meeting 2026-10-20. A 2026–2027 schedule PDF is linked from the page. |
| Feeds | None (no RSS or iCal). |

Tax-abatement items and public hearings appear as agenda line items, not as separate notices. Texas Open Meetings Act posting is generally 72 hours before a meeting, so lead time is short.

**Rating: semi-automate** — detect new agenda PDFs automatically, extract text, keyword-flag (abatement, Chapter 312/381, LNG, SpaceX, Port), mark all as `needs_review`. Scanned PDFs need a human.

---

## 4. Port of Brownsville / Brownsville Navigation District

**Correction (2026-10-27, second pass):** an earlier draft of this file listed `portofbrownsville.org` and its iCal feed as this port's calendar. That site belongs to the **Port of Brownsville in Washington State** (its agenda gives a Bremerton, WA address and cites Washington law). It has nothing to do with the Brownsville Navigation District and must never be used as a source.

| Channel | URL | Format | robots.txt | Cadence |
|---------|-----|--------|-----------|---------|
| **Commission page (current agendas)** | https://www.portofbrownsville.com/commission/ | HTML list of agenda PDFs, amended agendas, minutes, YouTube video per meeting. Agenda PDFs under `/wp-content/uploads/<year>/<month>/`. Linked "Agendas and Minutes" page: `/commission/agendas/`. | **Not retrievable.** The host answered one request, then refused the next several (robots.txt, `/commission/agendas/`, an agenda PDF). Treat as possible bot protection. | Recent regular board meetings: 2026-08-19, 2026-09-02, 2026-10-07 (with amended agenda), 2026-10-20. Roughly every two weeks. No regular day/time stated. |
| Older agenda archive | https://www.portofbrownsville.com/agenda/ | Date list with "Read More" links | Not retrievable | Latest entry 2026-04-15; superseded by the Commission page |
| Tax-rate notice | https://www.portofbrownsville.com/notice-about-2026-tax-rates/ | HTML | Not retrievable | Annual |

Lease items: agenda contents were **not verified**. The current agenda PDFs could not be fetched.

**Update, Dec 2026:** robots.txt was later read from a browser, and it allows everything. A polite daily fetch from GitHub Actions was then tried (descriptive User-Agent, 10-second spacing). The site answered every scheduled run from Dec 2 to Dec 12 with **HTTP 403 Forbidden**, and the automated fetch was removed. We treat a 403 to an honestly identified client as "automated access not allowed" and don't try to get around it.

**Rating: manual-only** (weekly browser save plus `fetch_port.py --html`; steps are in REVIEW.md) until (a) robots.txt can be read and (b) the Port confirms automated reads of the Commission page are acceptable. If both check out, this becomes **semi-automate** (detect new agenda PDFs on one page, keyword-flag lease/LNG/SpaceX items, all `needs_review`).

---

## 5. City of Starbase

| Channel | URL | Format | robots.txt | Cadence |
|---------|-----|--------|-----------|---------|
| Commission meetings | https://www.starbase.texas.gov/city-commission-meetings | Single HTML list (back to May 2025), each meeting with PDF/DOCX agenda, packet, minutes; some links are `#` placeholders | **No restrictions** — file contains only a Sitemap line | 2–4 meetings/month, special meetings common. **Next: Special Meeting 2026-10-28, 7:00 PM.** |
| Beach & road access | https://www.starbase.texas.gov/beach-road-access | HTML status text + PDF closure orders (mayoral/executive orders), numbered | No restrictions | Per closure; orders issued under Texas Space Commission Order No. 2025-02 and city ordinance |
| Text alerts | Text "BEACH" to the number on the beach page | SMS | n/a | Real time |

The site navigation includes a "C-4 Annexation" link; no listed meeting title mentions annexation, so annexation items would have to be found inside agenda PDFs.

Note: beach closure orders are not decision windows in the participation sense (no public comment), but they matter to residents. Recommend displaying them as `meeting`-adjacent notices only if you want them — open question below.

**Rating: semi-automate** — the meetings list is one predictable HTML page; parse meeting title/date/agenda link, flag as `needs_review` if the date text doesn't parse cleanly.

---

## 6. Texas Legislature — 90th Regular Session

| Item | Detail | Source |
|------|--------|--------|
| Convenes | **Tuesday, January 12, 2027, at noon — VERIFIED** | [Texas Legislative Council, Dates of Interest](https://tlc.texas.gov/docs/legref/Dates-of-Interest.pdf) |
| Bill prefiling opens | **Monday, November 9, 2026 — VERIFIED** | Same |
| RSS feeds | `https://capitol.texas.gov/MyTLO/RSS/RSS.aspx?Type=upcomingmeetingshouse` and `...upcomingmeetingssenate`; also calendar and daily-bill feeds. Feeds are by chamber/type only, not by committee or subject. | [TLO RSS page](https://capitol.texas.gov/MyTLO/RSS/RSS.aspx) |
| Upcoming committee meetings (HTML) | `https://capitol.texas.gov/Committees/MeetingsUpcoming.aspx?Chamber=H` (also `S`, `J`) | TLO site map |
| robots.txt | **RSS and `/Committees/` permitted.** **`/BillLookup/` is disallowed** (also `/Search/`, `/Reports/`, `/TLODOCS/`, `/TLOWebServices/`, `/MyTLO/Alerts/`, `/MyTLO/Billlist/`). The File Downloads page sits under `/BillLookup/`, so it is off-limits to automation. | capitol.texas.gov/robots.txt |
| Cadence | Daily during session | — |

**Rating:** committee hearings — **automate** via RSS, keyword-filtered (LNG, Port, spaceport, Cameron, Brownsville, abatement, Chapter 403/JETI); session dates — **manual** (fixed, already verified); individual bills — **manual-only** under the robots constraint.

---

## Automation constraints carried into Phases 2–3

- User-Agent: `WhoDecides/0.1 (+<project URL>)` — descriptive, no personal email.
- ≥2 seconds between requests to the same host.
- Re-check robots.txt at the start of every run; if a path becomes disallowed, the fetcher stops and logs it.
- No collection of commenter, landowner, or resident names. Federal Register notices and agendas can contain individual names (e.g., in comment lists or addresses); fetchers keep only title, docket, dates, institutional body, and URL.
- Phase 1 added no dependencies.
