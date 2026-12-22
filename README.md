# Scholar Ledger

Term-by-term progress reports for family-funded school scholarships. Teachers record how each scholar is doing, the school office sends every donor family a one-page report, and a public page shows the impact while respecting parent consent.

Built as volunteer community tech for small school trusts in Pakistan. React + FastAPI, with mock data only.

![Public scholarship page](screenshots/01-public-desktop.png)

## Why this exists

Many school trusts in Pakistan run scholarships that a single family pays for, often named after a parent or grandparent. The family keeps giving year after year, but usually all they hear back is a thank-you paragraph in the annual report. They never see how the children they support are actually doing.

Small trusts rarely have IT staff, so the fix has to be simple. It needs to be quick enough for a teacher to fill in on a phone, and plain enough that a principal can run it without training.

## What it does

- **Teachers** record each scholar's attendance, a grade band and one thing the child did well. It takes about a minute per child, once a term, on a phone.
- **The school office** sees who is behind, previews each fund's report and sends it to the family by email or WhatsApp with one click. It also manages funds, scholars, people, invite codes and terms.
- **Donor families** sign in to see only their own fund, with an attendance chart across terms, a one-page PDF and a private link they can forward to relatives.
- **The public page** lists the funds, who they help and the overall numbers. A child appears only if the parents agreed, and only by first name and initials.
- **The annual report export** downloads a CSV that becomes the scholarship section of the trust's annual report, so nobody has to retype it.

Parents control three things separately: whether their child is named in the family report, shown on the public page, and photographed. These rules are enforced by the server, not just hidden in the interface.

Sending is simulated in this demo. A "send" is saved to an outbox and labelled "Demo: not actually sent". No email or WhatsApp service is ever contacted.

| School office | Teacher on a phone | Family report |
|---|---|---|
| ![Office home](screenshots/04-admin-home-desktop.png) | ![Teacher entry form](screenshots/14-teacher-entry-phone.png) | ![Sponsor view](screenshots/17-sponsor-home-desktop.png) |

A sample one-page family report is in [docs/sample-family-report.pdf](docs/sample-family-report.pdf). More screens are in [screenshots/](screenshots).

## Run it

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 20+](https://nodejs.org/).

**Windows:** double-click `start.bat`. The first run installs dependencies, then the app opens at http://localhost:5174.

**Any system:**

```bash
# terminal 1: API on port 8765 (creates and seeds the database on first start)
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8765

# terminal 2: website on port 5174
cd frontend
npm install
npm run dev
```

To start over with fresh demo data, stop the server and run `python reset_db.py` in `backend/`.

## Demo accounts

All passwords are `demo1234`. The sign-in page also has one-click buttons for each role.

| Role | Email |
|---|---|
| School office | admin@demo.pk |
| Teacher | teacher@demo.pk (also teacher2, teacher3) |
| Donor family | sponsor@demo.pk (also sponsor2 to sponsor4) |

To try sign-up, use invite code `TEACH-2027` (teacher) or `FAMILY-2027` (donor family). Each code works once.

Every person, fund, email and phone number in the seed data is made up.

The full walk-through of each role, covering what they can and cannot see, is in [Scholar_Ledger_User_Guide.docx](Scholar_Ledger_User_Guide.docx).

## How it is built

| Part | Stack |
|---|---|
| API | FastAPI, SQLAlchemy, SQLite, JWT auth (PyJWT), bcrypt |
| PDF reports | ReportLab, one A4 page per fund per term |
| Website | React 18, Vite, React Router, plain CSS, small inline SVG charts |
| Tests | pytest (21 API tests), Playwright end-to-end walk-through (101 checks across all roles, desktop and phone) |

```
backend/
  app/            routes (auth, admin, progress, reports), models, PDF, seed data
  tests/          API tests, run on a temporary database
  reset_db.py     wipe and reseed the demo data
frontend/
  src/pages/      one file per screen
  src/styles.css  the whole design system
tests/e2e/        Playwright scripts that click through the app as each role
screenshots/      every screen at desktop and phone width
SPEC.md           data model, API contract, consent rules and design decisions
```

Some details worth knowing:

- Every API route checks the user's role, and fund and scholar ownership is checked inside each route, so a family can never load another fund's report by changing a number in the URL.
- Private report links use random tokens and never expose the family's contact details.
- Photo uploads are checked by their file contents (JPEG or PNG only, up to 2 MB), not by the file name.
- CSV cells that start with `=`, `+`, `-` or `@` are escaped so spreadsheets don't run them as formulas.

Run the tests:

```bash
cd backend && python -m pytest
# end to end: start both servers first, then
pip install playwright && playwright install chromium
python tests/e2e/walkthrough.py
python tests/e2e/phone_checks.py
```

## Using it for a real trust

The app shows "Demo School Trust" by default. Set the `SL_TRUST_NAME` environment variable to show a different name. On Windows, copy `trust.local.bat.example` to `trust.local.bat` and edit it.

A real deployment would also need:

- real email and WhatsApp sending
- hosting with HTTPS
- nightly backups of the SQLite file
- a strong `SL_SECRET`
- password reset and limits on repeated login attempts
- consent forms collected from parents before any data goes in

## License

MIT
