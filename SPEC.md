# Scholar Ledger: build contract

A demo MVP for a small Lahore school trust. Each named scholarship fund gets a one-page progress report each term that goes to the donor family, plus a public page that respects parental consent.
Everything is mock data. Nothing is really sent.

Both builders follow this file exactly. If something is missing, take the smallest choice that fits and write it down in README.md under "Decisions".

---

## 0. Layout and run

```
Scholar_Ledger_MVP/
  backend/   app/main.py, db.py, models.py, auth.py, seed.py, pdf.py, routes/*.py
             reset_db.py, uploads/ (gitignored), scholar_ledger.db (created on start)
  frontend/  Vite + React (JS) + react-router-dom. src/main.jsx, App.jsx, api.js, styles.css, pages/*.jsx
  tests/     test_api.py (pytest + FastAPI TestClient, uses a temp DB)
  SPEC.md  README.md
```
- Backend: `cd backend && python -m uvicorn app.main:app --port 8765`. Seed runs on startup if the `users` table is empty. `python reset_db.py` deletes the DB and uploads, then reseeds.
- Frontend: `cd frontend && npm install && npm run dev`, port **5174**, Vite proxy `/api -> http://127.0.0.1:8765`.
- Config constants live in `backend/app/db.py`: `TRUST_NAME` (env `SL_TRUST_NAME`, default "Demo School Trust"), `SECRET = os.environ.get("SL_SECRET", "demo-secret-change-me")`, `PUBLIC_BASE = "http://localhost:5174"` (used to build share URLs).
- Every page (and the PDF footer) carries this line: **"Demo version. All names and figures are made up."**

## 1. Data model (SQLite via SQLAlchemy)

| table | fields |
|---|---|
| users | id, email (unique, stored lowercase), password_hash (bcrypt), name, role (`admin`\|`teacher`\|`sponsor`), fund_id (FK, sponsor only), phone, is_active (bool, default true), created_at |
| funds | id, name, family_name, description (≤400), criteria (≤400), established_year, contact_email, contact_phone, preferred_channel (`email`\|`whatsapp`), is_active, created_at |
| scholars | id, fund_id (FK), teacher_id (FK users, role teacher), first_name, last_name, class_name (e.g. "Grade 6"), joined_year, consent_report, consent_public, consent_photo (bools), is_active |
| terms | id, name ("Autumn 2026"), start_date, end_date, is_current (exactly one true) |
| progress_entries | id, scholar_id, term_id, teacher_id, attendance_pct (int 0-100), grade_band (`A`\|`B`\|`C`\|`D`\|`E`), achievement (1-140 chars), note (0-280, optional), photo_path (nullable), updated_at. UNIQUE(scholar_id, term_id) |
| invites | id, code (unique), role, fund_id (required when role=sponsor), created_by, used_by (nullable), used_at, created_at |
| reports | id, fund_id, term_id, token (`secrets.token_urlsafe(16)`), generated_at, generated_by. UNIQUE(fund_id, term_id). Regenerating keeps the token and updates generated_at |
| outbox | id, report_id, channel (`email`\|`whatsapp`), recipient, message (text), sent_at, sent_by. Status is always `simulated` |

No hard deletes for funds, scholars or users: they get `is_active=false` (shown as "Archived"). Only unused invites can be deleted.

### Consent rules (enforced in the backend, never only in the UI)
- `consent_report=false`: the scholar is left out of the fund report, PDF and share link by name. Report shows "1 more scholar, not named at the family's request". Their numbers still count in aggregates.
- `consent_photo=false`: photo upload is refused (400). Photos are only ever shown in fund reports, never on the public page.
- `consent_public=true` is the only way a scholar appears publicly: first name + initials avatar only. No last name, class, grades or photo.
- Public aggregates (counts, average attendance, number of achievements) include every active scholar. They are numbers only.
- CSV export: scholar name is "First L." if `consent_public`, otherwise "Name withheld".

### Who sees what
| | admin | teacher | sponsor | public / share link |
|---|---|---|---|---|
| funds | all, edit | none | own fund, read | public page fields |
| scholars | all, edit | assigned to them, read | via own fund report | consent_public first names |
| progress | all, edit any term | own scholars, write **current term only** | own fund report | share link = that one report |
| users, invites, terms, outbox, export, stats | yes | terms read | terms read | no |

## 2. API (all under `/api`, JSON, auth = `Authorization: Bearer <jwt>`)

JWT: HS256, payload `{sub: user_id, role, exp}` (12 h). Inactive user = 401. Wrong role or someone else's fund/scholar = 403. Missing = 404. Bad input = 422 (Pydantic) or 400 with `{"detail": "plain sentence"}`.
Every non-public endpoint uses a `require(*roles)` dependency. Fund/scholar ownership is checked in the handler.

Shapes used below:
- **User** `{id, email, name, role, fund_id, fund_name, phone, is_active}`
- **Fund** `{id, name, family_name, description, criteria, established_year, contact_email, contact_phone, preferred_channel, is_active, scholar_count, sponsor_count}`
- **Scholar** `{id, first_name, last_name, class_name, joined_year, fund_id, fund_name, teacher_id, teacher_name, consent_report, consent_public, consent_photo, is_active}`
- **Term** `{id, name, start_date, end_date, is_current}`
- **Entry** `{id, scholar_id, term_id, teacher_id, attendance_pct, grade_band, achievement, note, has_photo, photo_url, updated_at}`

| method | path | role | request | response |
|---|---|---|---|---|
| GET | /health | public | | `{ok: true}` |
| POST | /auth/login | public | `{email, password}` | `{token, user: User}`; 401 "Email or password is wrong." |
| GET | /auth/invite/{code} | public | | `{role, fund_name}`; 404 if unknown or used |
| POST | /auth/signup | public | `{code, name, email, password (≥8), phone?}` | `{token, user}`. Code fixes role and fund, then is marked used. 400 bad/used code, 409 email taken |
| GET | /me | any | | User |
| GET | /funds | admin, sponsor | | `[Fund]` (sponsor: only own) |
| GET | /funds/{id} | admin, own sponsor | | Fund |
| POST | /funds | admin | Fund fields (no id/counts) | Fund |
| PATCH | /funds/{id} | admin | any Fund fields | Fund |
| GET | /scholars?fund_id=&teacher_id=&active= | admin, teacher | | `[Scholar]` (teacher: forced to own) |
| POST | /scholars | admin | Scholar fields | Scholar |
| PATCH | /scholars/{id} | admin | any Scholar fields | Scholar |
| GET | /teacher/roster | teacher | | `{term: Term, scholars: [{scholar: Scholar, entry: Entry\|null}]}` for the current term, pending first |
| GET | /users?role= | admin | | `[User]` |
| PATCH | /users/{id} | admin | `{name?, phone?, is_active?, fund_id?}` | User. 400 when deactivating yourself |
| GET | /invites | admin | | `[{id, code, role, fund_id, fund_name, used_by_name, used_at, created_at}]` |
| POST | /invites | admin | `{role, fund_id?}` | invite. Code format `TEACH-XXXX`, `FAMILY-XXXX`, `ADMIN-XXXX` (4 random uppercase letters/digits) |
| DELETE | /invites/{id} | admin | | 204; 400 if used |
| GET | /terms | any | | `[Term]` newest first |
| POST | /terms | admin | `{name, start_date, end_date}` | Term |
| POST | /terms/{id}/make-current | admin | | Term |
| GET | /progress?term_id=&fund_id=&scholar_id= | admin, teacher | term defaults to current | `[Entry + scholar_name, fund_name]` (teacher: own scholars) |
| PUT | /progress | admin, teacher | `{scholar_id, term_id, attendance_pct, grade_band, achievement, note?}` | Entry (upsert). Teacher: own scholar + current term only |
| POST | /progress/{id}/photo | admin, owning teacher | multipart `file` | Entry. JPEG/PNG only (check magic bytes), ≤2 MB, saved as `uploads/<uuid>.<ext>`; 400 if no consent_photo |
| DELETE | /progress/{id}/photo | admin, owning teacher | | Entry |
| GET | /photos/{entry_id}?share=token | admin, owning teacher, own sponsor, or valid share token for that fund+term | | image bytes; 404 if consent_photo is false |
| GET | /reports | admin | `?term_id=` (default current) | `[{fund_id, fund_name, entries_done, scholars, report: {token, generated_at}\|null, last_sent: {channel, sent_at}\|null}]` |
| GET | /reports/{fund_id}/{term_id} | admin, own sponsor | | **ReportData** (preview) |
| POST | /reports/{fund_id}/{term_id}/generate | admin | | `{token, share_url, pdf_url, generated_at}` |
| GET | /reports/{fund_id}/{term_id}/pdf | admin, own sponsor | | `application/pdf`, filename `<fund-slug>-<term-slug>.pdf`, built fresh each call |
| POST | /reports/{fund_id}/{term_id}/send | admin | `{channel: "email"\|"whatsapp"}` | `{outbox: OutboxItem, demo: true}`. Generates the report first if needed. **Never contacts any real service** |
| GET | /outbox | admin | | `[OutboxItem]` newest first. OutboxItem = `{id, fund_name, term_name, channel, recipient, message, sent_at, sent_by_name, status: "simulated"}` |
| GET | /share/{token} | public | | ReportData without `report.token` admin fields; 404 if unknown |
| GET | /share/{token}/pdf | public | | PDF |
| GET | /public | public | | `{trust_name, funds: [{id, name, family_name, description, criteria, established_year, scholar_count, avg_attendance_latest, scholars: [{first_name, initials}]}], impact: {funds, scholars, terms_reported, avg_attendance, achievements}}` (active funds only) |
| GET | /export/csv?term_id= | admin | all terms if absent | `text/csv`, columns: `fund,family,term,scholar,class,attendance_pct,grade_band,achievement` |
| GET | /admin/stats | admin | | `{term: Term, funds, scholars, teachers, sponsors, entries_done, entries_expected, pending_by_teacher: [{teacher_id, teacher_name, pending}], reports_sent_this_term, recent_outbox: [OutboxItem] (5)}` |

**ReportData**
```json
{ "trust_name": "...", "fund": Fund, "term": Term,
  "summary": {"scholars": 6, "entries": 5, "avg_attendance": 91, "grade_bands": {"A":2,"B":2,"C":1,"D":0,"E":0}, "achievements": 5},
  "trend": [{"term_id": 1, "term_name": "Autumn 2025", "avg_attendance": 88, "entries": 6}],
  "scholars": [{"first_name": "Ayesha", "last_initial": "K", "initials": "AK", "class_name": "Grade 7",
                "attendance_pct": 94, "grade_band": "A", "achievement": "...", "note": "...", "photo_url": null}],
  "pending": 1, "hidden_count": 0,
  "report": {"token": "...", "share_url": "http://localhost:5174/r/<token>", "pdf_url": "/api/reports/1/3/pdf", "generated_at": "..."} }
```
`trend` covers every term up to and including this one. `pending` = consenting scholars with no entry yet (listed by name, entry fields null). `report` is null until generated.

**Simulated send message** (stored in outbox): `"Assalam o Alaikum {family_name} family, the {term} report for the {fund} is ready: {share_url}. With thanks, {TRUST_NAME}."` Recipient = fund contact_email (email) or contact_phone (WhatsApp).

### PDF (reportlab, A4, one page)
Header band in Ink with the fund name in serif (Times-Bold) and trust name. Then: term, a three-figure summary row (scholars, average attendance, achievements), a small attendance trend line, a table of scholars (initials circle, name "Ayesha K.", class, attendance, grade, achievement). Optional photo thumbnails only with consent. Footer: share URL, generated date, demo line. Use the palette hex values below. Built-in fonts only (Times-Bold headings, Helvetica body). Must stay on one page: truncate notes, max 12 rows, then "and N more".

## 3. Mock seed (fictional only)
- Terms: Autumn 2025, Spring 2026, **Autumn 2026 (current)**.
- Funds (made up): Rahat Ara Memorial Fund (Qureshi family), Mian Nazir Ahmed Scholarship (Nazir family), Bilqees Bano Girls' Education Fund (Siddiqui family), Anwar Science Fund (Malik family). Short warm descriptions and plain criteria.
- 22 scholars across funds (6/6/5/5), classes Grade 4 to 10, Pakistani names. About 3 with `consent_public=false`, 2 with `consent_report=false`, roughly half `consent_photo=true`. No photo files seeded.
- Users (password `demo1234`): admin@demo.pk (Saima Rauf, office), teacher@demo.pk (Farah Naveed), teacher2@demo.pk (Usman Tariq), teacher3@demo.pk (Hina Javed), sponsor@demo.pk (Qureshi family, fund 1), sponsor2/3/4@demo.pk (funds 2-4). Phones `0300-0000001` upward, fund contacts `family1@demo.pk`...
- Progress: full entries for the two past terms with believable variation; current term about 60% filled. teacher@demo.pk has at least 3 pending.
- Reports + outbox: past two terms generated and "sent" for all funds (mix of email and WhatsApp). Nothing sent for the current term.
- Invites: `TEACH-2027` (teacher) and `FAMILY-2027` (sponsor, fund 1), unused.
- Seed is deterministic (`random.seed(7)`).

## 4. Frontend routes

Shared: thin demo strip at top. After login, redirect by role (`/admin`, `/teacher`, `/sponsor`). Token in `localStorage` (wrapped in try/catch). A route guard sends unauthenticated users to `/login` and wrong roles to their own home. `api.js` is one `fetch` wrapper that adds the token and turns `detail` into an error message.

| route | who | shows |
|---|---|---|
| `/` | public | Hero: trust name, one sentence on what the funds do, and the fund plaques right away (each plaque: fund name, family, criteria, scholar count, initials avatars of consenting scholars). Then an impact strip (scholars supported, average attendance, achievements this year), then "How reports reach families" (3 real steps: teacher records, office reviews, family receives). Sign in link. |
| `/login` | public | Email + password. Under it, "Try a demo account": three buttons (School office, Teacher, Donor family) that log in instantly. |
| `/signup` | public | Invite code first (`?code=` prefill); on valid code show "You are joining as a teacher" / "as the Qureshi family for Rahat Ara Memorial Fund", then name, email, phone, password. |
| `/r/:token` | public | The family report page: fund plaque, term, summary, trend chart, scholar rows, Download PDF. No app nav. |
| `/admin` | admin | Dashboard: current term, progress meter (entries done / expected), pending by teacher, reports sent this term, recent outbox, quick links. |
| `/admin/funds`, `/admin/funds/:id` | admin | Fund list; create/edit form; detail with scholars, sponsors, contact, past reports. |
| `/admin/scholars` | admin | Table with fund + teacher filters; add/edit in a side panel; three consent toggles with plain labels. |
| `/admin/people` | admin | Users table (activate/archive) and invite codes (create, copy, delete unused, signup link). |
| `/admin/terms` | admin | Terms list, add term, make current. |
| `/admin/reports` | admin | Term picker, one row per fund: entries done, Preview, Generate, Send by email, Send by WhatsApp, PDF. Sending shows a toast "Recorded in outbox. Demo: not actually sent." |
| `/admin/reports/:fundId/:termId` | admin | Same view as the family sees, plus copy share link. |
| `/admin/outbox` | admin | Simulated sends, each tagged "Demo: not actually sent". |
| `/admin/export` | admin | Term picker, Download CSV, short note on how it feeds the annual report. |
| `/teacher` | teacher | Current term, "X of Y done", scholars list with pending first; tap a scholar to fill. |
| `/teacher/entry/:scholarId` | teacher | Mobile-first form: attendance (number + slider), grade band (5 large segmented buttons), achievement (140 counter), note (280 counter), photo (only if consent). Save then back to list with the next pending scholar offered. |
| `/sponsor` | sponsor | Own fund report: term picker, summary, attendance trend across terms, scholar rows, Download PDF, Copy private link (if generated). |

Charts are small inline SVG components (trend line, progress meter, grade band bar). No chart or UI libraries.

## 5. Design direction

**Subject**: a Lahore school trust telling a family how the children their fund supports are doing. Materials of that world: ruled ledger books, register attendance marks, lapis and turquoise kashi tilework from old Lahore, marigold garlands at school functions, names painted on donor plaques in a school hall.

**Palette**
| name | hex | role |
|---|---|---|
| Chalk | `#F4F7F6` | page background (cool, faintly green, not cream) |
| Register Ink | `#1E2A47` | text, header band, PDF header |
| Kashi Blue | `#2A5BA8` | primary actions, links, focus ring |
| Tile Teal | `#1C7A6C` | progress, attendance, success |
| Marigold | `#E2A62B` | the plaque ribbon and achievement marks only |
| Ledger Rule | `#D6DEE3` | table rules, borders |
Plus white `#FFFFFF` for surfaces and Madder `#B23A48` for errors only. Dark mode is not required.

**Type** (Google Fonts)
- Literata (600/700): fund names, page titles, plaque text. The serif is where the names live, like lettering on a donor plaque.
- Atkinson Hyperlegible (400/700): all UI and body. Chosen for a principal reading on a phone. Numbers use `font-variant-numeric: tabular-nums`.
- Scale: 14 / 16 (body) / 20 / 26 / 36 / 48 px, line-height 1.5 body, 1.2 headings. Line length under 75ch.

**Layout**: left-aligned throughout. App: a narrow Register Ink sidebar with role nav (collapses to a top bar with a menu button under 760px), content max 1080px. Data sits in ruled ledger tables (horizontal Ledger Rule lines, no zebra, no card per row). The public page is a single column with fund plaques in a two-column grid that drops to one.

```
+--------------------------------------------------+
| demo strip                                       |
+--------+-----------------------------------------+
| Scholar|  Autumn 2026                            |
| Ledger |  Rahat Ara Memorial Fund  (serif)       |
|        |  ===== progress meter =====  14 of 22   |
| nav    |  ------------------------------------   |
|        |  AK  Ayesha K.  Grade 7  94%  A  ...    |
|        |  ------------------------------------   |
+--------+-----------------------------------------+
```

**The one bold thing: the fund plaque.** White panel, 10px radius, a 6px Marigold ribbon on the left edge, fund name large in Literata, family name below in small Atkinson. It appears on the public page, the report header, the sponsor home and the PDF. Everything else stays quiet: 4px radius on inputs and buttons, 1px rules, one soft shadow only on the plaque and modals.

**Principles**
- One accent per job: Kashi Blue = act, Tile Teal = progress, Marigold = honour. Never decorative gradients.
- Initials avatars are tinted circles (Kashi/Teal/Marigold tints picked by name hash), never stock faces.
- No ALL CAPS labels, no eyebrow text above headings, no "→" on buttons, no middle-dot meta strings, no monospace.
- Motion: only on user action (panel slide, toast, save confirm). Respect `prefers-reduced-motion`.
- Quality floor: works at 360px wide, visible focus ring (2px Kashi Blue), labels on every input, 4.5:1 contrast, buttons ≥44px tall on the teacher form.

## 6. Copy voice
Plain, warm, short, sentence case. Written for a school principal and a donor family, not for engineers.
- Say "fund", "scholar", "family", "term report", "school office". Not "entity", "record", "submit", "dashboard widget".
- Buttons say what happens: "Save progress", "Send to family by WhatsApp", "Download PDF", "Copy private link".
- Empty states direct: "No progress yet this term. Your scholars are listed below."
- Errors say what to fix: "That invite code has already been used. Ask the school office for a new one."
- Every simulated send says: "Demo: not actually sent."

## 7. Done means
- `pytest tests` passes: login per role, signup with both seed codes (and reuse refused), role/ownership 403s (teacher on another teacher's scholar, sponsor on another fund, teacher on past term), consent filtering on /public, report and CSV, photo validation, PDF returns `%PDF`, send writes outbox and makes no network call.
- `npm run build` succeeds. Every route above loads with seed data and no console errors.
- Demo walk-through works: public page, admin generates and sends a report, teacher fills a pending scholar on a phone-width screen, sponsor sees the new term and downloads the PDF, share link opens logged out.

---

## Backend notes

Written by the backend builder. Everything in sections 1-3 is implemented; these are the small choices and additions.

- **Tests** live in `backend/tests/` (`test_api.py` + `conftest.py`), not a root `tests/` folder. Run `cd backend && python -m pytest`. They use a temp DB via env vars `SL_DB` and `SL_UPLOADS` (both optional; defaults are `backend/scholar_ledger.db` and `backend/uploads`).
- **Extra module** `app/schemas.py` holds request models and the output shapes. Routes are `routes/auth.py`, `admin.py`, `progress.py`, `reports.py`.
- **`GET /auth/invite/{code}`** also returns `family_name` (null for staff codes), so the signup page can say "as the Qureshi family for Rahat Ara Memorial Fund".
- **Photos and `<img>` tags**: browsers do not send the Bearer header for images. In ReportData, `photo_url` carries `?share=<token>` once the report is generated, so it works in an `<img>`. `Entry.photo_url` (teacher/admin screens) has no token: fetch it with the auth header and show it as a blob URL. Sponsors and share links never get photos of scholars with `consent_report=false`. No auth on a photo request is 401.
- **Share view** (`/share/{token}`): `report` is `{pdf_url: "/api/share/<token>/pdf", generated_at}` (no token or share_url), and `fund` leaves out `contact_email`, `contact_phone`, `preferred_channel`.
- **Teachers** can add or remove photos only on their own scholars in the current term (same rule as progress).
- **Report rows**: active scholars with `consent_report` only, those with an entry first, then pending, by first name. Summary counts every entry in the term for the fund.
- **Public impact**: `avg_attendance` is for the most recent term that has entries; `achievements` counts all recorded achievements across all terms (so the page should say "achievements recorded", not "this year"). `avg_attendance_latest` per fund follows the same rule.
- **`reports_sent_this_term`** = number of funds whose current-term report has at least one outbox row.
- **CSV**: text cells starting with `= + - @` get a leading `'` so spreadsheets do not run them as formulas. Filename `scholar-ledger-<term-slug>.csv` or `scholar-ledger-all-terms.csv`.
- **PATCH bodies** ignore unknown keys (sending a whole Fund or Scholar object back is fine). A `null` value is ignored, except `teacher_id`, `joined_year` and `established_year`, which can be cleared.
- **Login** for an archived account returns the same 401 "Email or password is wrong."
- **Timestamps** are UTC ISO strings ending in `Z`; dates are `YYYY-MM-DD`.
- **Seed**: report tokens are random on each reset (everything else follows `random.Random(7)`). All demo accounts share one bcrypt hash of `demo1234`. Teacher@demo.pk starts with 4 pending scholars; 13 of 22 entries exist for Autumn 2026. Scholars with `consent_report=false`: Mahnoor S. (fund 1) and Rimsha A. (fund 3); those two plus Danish M. (fund 2) have `consent_public=false`.
