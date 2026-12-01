# Changelog

Notable changes to ClinicFlow, newest first. Each entry says what changed,
why, and anything that has to be done when deploying it.

## 2026-12-01 — Demo clinic clean-up

### Added
- **Expired demo clinics are deleted.** Before, every "Explore the demo"
  left a clinic behind forever: 24 patients, about 70 appointments and
  13 follow-ups each since the realistic demo data. A demo clinic can only
  be opened with the sign-in token created with it: the password is
  random and never shown, and tokens aren't refreshed. So it is deleted,
  with everything in it, once that token has expired plus an hour's margin
  (2 hours by default; follows `JWT_ACCESS_TOKEN_EXPIRES_MINUTES`).
  - **When:** each new demo deletes up to 50 expired demo clinics, oldest
    first. This needs no cron job, which Render's free tier doesn't have.
    It's housekeeping: a failure is logged and never affects the visitor's
    demo.
  - **By hand:** `flask demo-cleanup` deletes all expired demo clinics in
    batches; `--dry-run` only counts them.
  - **Safety:** clinics now carry `is_demo`. Only those are considered,
    and the DELETE repeats the condition itself, so a real clinic can never
    be removed by it. Everything else cascades from the clinic in the
    database.
- The privacy page and the demo banner say demo clinics are deleted.

### Migration
`e8b3c6d10a27` adds `clinics.is_demo` (default false) and a partial index
on `created_at` for demo clinics. It marks existing demo clinics: those
whose users have the demo email domain (real sign-ups refuse it), plus
any clinic with no users at all that carries the demo's name (only
possible after manual database work; nobody can sign in to one). Tested
up, down and up on a local database with 43 clinics, 17 of them real: all
17 stayed unmarked, and `flask db check` reports models and migrations in
step.

### Verification
- Backend: 284 tests pass. 10 new in `tests/test_demo_cleanup.py`:
  - an expired demo is deleted with its users, patients, appointments
    and follow-ups;
  - a demo one minute inside its retention is kept;
  - a 400-day-old real clinic is never touched;
  - a new demo tidies up expired ones and stays usable itself;
  - batches are oldest first;
  - a failing clean-up doesn't break the demo;
  - the command's dry run and batched run work.
- Locally, the command deleted 22 expired demo clinics and left every real
  clinic and recent demo alone.

### Deploying
Render runs the migration on start. After that, the first new demo
starts clearing the backlog, 50 at a time. No new environment variables.

## 2026-12-01 — Sign-in redirects

### Security
- **Open redirect after sign-in.** The sign-in form followed `?next=`
  whenever it started with `/` but not `//`. Browsers read `/\evil.com`
  as `//evil.com`, so a crafted sign-in link could send someone to
  another site straight after they signed in, which is a common phishing
  step. `next` is now parsed the way a browser parses it and followed
  only if it stays on this site (`frontend/lib/safe-redirect.ts`). The
  sign-in and register pages and API routes are never destinations.
  28 unit tests (`frontend/tests/safe-redirect.test.mjs`, `npm test`)
  cover backslashes, tabs, newlines, protocol-relative and absolute URLs.

### Fixed
- **Redirect loop when a session stopped working.** If the session
  cookie was still there but the API refused it (an expired or changed
  key, a deleted user or clinic), the app layout sent the visitor to
  `/login`, and `proxy.ts` sent anyone with a cookie back to the
  dashboard. The browser bounced between the two until it gave up with
  "too many redirects", and the only way out was clearing cookies.
  - On a 401 the layout now goes through `/api/auth/session-ended`. That
    route removes the cookie, then shows sign-in with "Your session has
    ended", and returns the visitor to the same page afterwards.
  - The route asks the API before removing anything, so a link to it
    from another site can't sign anyone out.
  - The same happens when a page's data request gets a 401 mid-session.
  - The "session ended" note travels in a short-lived cookie sent only
    to `/login`, not in the URL. Next.js prefetches pages, and a prefetch
    can be what discovers the dead session; the note must still reach the
    page the visitor actually sees.
- **A server outage signed people out.** Any failed session check (the
  API asleep, down or erroring) redirected to sign-in. Now only a 401
  does; anything else shows "ClinicFlow is taking a moment" with a "Try
  again" button, and the visitor stays signed in.

### Improved
- After signing in you return to the page you asked for, including its
  filters (`/appointments?status=no_show`). Before, the query was dropped.
- Visiting `/login?next=/patients` while already signed in goes on to
  `/patients` instead of always to the dashboard.

### Verification
- Frontend: `npm test` 28 passing; `tsc` and `eslint .` clean; production
  build passes.
- Browser run on a production build, 20 checks:
  - deep link with filters, then back to it after sign-in;
  - four `next` attacks, all ending on the dashboard;
  - signed-in `/login?next=` handling;
  - a forged clean-up link leaving a valid session alone;
  - a dead cookie: one redirect, cookie removed, message shown, back to
    the same page after sign-in, note cleared;
  - a user deleted mid-session;
  - the API stopped (retry screen, still signed in) and restarted (Try
    again works);
  - zero page errors.
- Regression: the earlier browser runs (main flows, follow-up logic)
  pass, and all 274 backend tests pass.

### Deploying
Frontend only. No backend change, migrations or environment variables.

## 2026-11-30 — Realistic demo data

### Changed
- **The demo clinic was rewritten** (`backend/app/services/demo_service.py`)
  to read like a real small clinic in Kenya, whatever day or time it is
  opened. It fixes every seed-data item from the second demo review:
  - First names now match the recorded gender (before, they were picked
    separately) and no full name repeats.
  - Children share a parent's surname and phone number and have no email.
    The parent is 28–44. Before, children had their own phone numbers.
  - About 60% of adults have an `example.com` email (before, none did).
    A quarter of phone numbers are stored in local format ("0712 345 678")
    and some are in the 011… range, all valid Kenyan mobile numbers.
  - Opening hours: Monday to Saturday (Saturday 8:00–11:30), closed on
    Sundays. Before, visits fell on any day. Today is always open, so the
    dashboard never shows "Today 0".
  - One booking per time slot, and a patient comes at most once a day.
    Before, the same patient could be double-booked.
  - Every patient has been seen at least once. Before, some patients had
    no visits at all.
  - Statuses follow the clock: earlier today is completed, later today is
    booked.
  - Two recent no-shows, one with a call-back follow-up already, plus
    cancellations in the past and ahead. Before, there were zero or one.
  - Reception notes on about 40% of visits ("Reminder SMS sent", "Paid by
    M-Pesa"), and always on no-shows and cancellations. Never clinical.
  - Follow-ups: never two open ones for one patient on one day, and every
    linked visit comes before its follow-up's due date.
- **Landing page preview** shows the demo's real numbers: 24 patients,
  4 today, 32 upcoming, 5 needing attention (was 142, 8, 31, 5). They are
  fixed by construction (`DEMO_METRICS`), and a test checks them against
  the dashboard.

### Fixed
- **The appointments page opened on the furthest-away visits.** The API
  listed appointments newest first, 20 per page, and the page reversed
  each page. So on "From today", page 1 started about a week out and
  today's visits were on the last page. The old demo had too few bookings
  to show this. With a start date the API now lists soonest first, and the
  page keeps the API's order. Without a start date (a history view) it's
  still newest first.

### Verification
- Backend: 274 tests pass (68 new). `tests/test_demo_data.py` checks each
  rule for every day of a week, at 07:00, 12:15 and 20:00, in three time
  zones (63 combinations), and the dashboard and follow-up counts against
  the landing preview. The rule checks passed 14 repeated runs. 2,646
  demos were generated in six time zones at seven times of day without
  an error (one rare failure found on the way and fixed: too few adults of
  parent age).
- Frontend: `tsc` and `eslint .` clean; production build passes.
- Browser, production build: dashboard 24 / 4 / 32 / 5 with the call-back
  in "Needs attention"; follow-ups 3 overdue, 2 due today, 4 upcoming,
  1 booked, 3 completed; appointments page 1 starts at Today and page 2
  continues; zero CSP violations and zero page errors.

### Deploying
No migration, no new environment variables. New demos use the new data;
existing demo clinics are untouched.

## 2026-11-30 — Follow-up and appointment logic

### Fixed
- **Booked patients were still listed as overdue.** A follow-up stayed
  overdue (and in the dashboard's "Needs attention") even after the
  patient had a visit booked, so staff were prompted to phone people who
  were already coming in. Open follow-ups whose patient has a scheduled or
  confirmed visit from the start of today now move to a new **Booked**
  group with the visit's time ("Booked Dec 4, 2026, 3:30 PM"), and are
  left out of overdue, due today, "Needs attention" and `overdue=true`.
  If the visit is cancelled or missed, the follow-up is overdue again on
  its own. Computed on read, not stored.
- **"Rebook" on a no-show erased the no-show.** It moved the same
  appointment back to "scheduled" at its old, past time, so the record of
  the missed visit disappeared and a scheduled visit sat in the past. The
  API no longer allows no-show → scheduled or confirmed (422, "Book a new
  appointment to see them again"); no-show → completed is allowed instead,
  to correct a no-show recorded by mistake. In the app, Rebook now opens a
  new booking for the same patient and visit type.
- **Searching 07… didn't find +254 7… numbers.** Patient search compares
  phone digits only and treats a leading 0 and 254 as the same.

### Added
- **When and by whom a follow-up was completed.** New columns
  `follow_ups.completed_at` and `completed_by_user_id`, set by Complete,
  with a CHECK keeping `completed_at` in step with the status. "Recently
  completed" is ordered by completion and shows "Completed Nov 28, 2026,
  by Ada Mwangi".
- **Call-back follow-up from a no-show.** "Add call-back follow-up" in a
  no-show's menu creates a follow-up due today, linked to the missed visit,
  with the reason filled in.
- Booked state on the patient page's follow-ups as well.

### Demo data
- Five demo patients get no future bookings; the open follow-ups go to
  them, so the demo's overdue and due-today lists are people who really
  need a call. One follow-up goes to a patient who is booked, to show the
  Booked group.
- A seeded follow-up only links to a visit from before its due date.
- Seeded completed follow-ups get a completion time and the demo user.

### Checked, unchanged
- `page=-1` (and any page below 1) is treated as page 1, and the response's
  `meta.page` says so. Standard behaviour, now documented in the README.

### Migration
`d5a2e7c41f90` adds the two columns, backfills `completed_at` for existing
completed follow-ups with `updated_at` (their last change, which for a
completed follow-up is almost always the completion), then adds the CHECK.
`completed_by` stays empty for those: it was never recorded. Tested up,
down and up again on a database with 32 completed follow-ups;
`flask db check` reports the models and migrations in step.

### Verification
- Backend: 206 tests pass (30 new, mostly in `tests/test_follow_up_logic.py`;
  the old "no-show can be rebooked" test is replaced by one asserting the
  no-show stays on record). The demo test passed 30 runs in a row.
- Frontend: `tsc` and `eslint .` clean; production build passes.
- Browser run on a production build: Booked section and badge, completion
  date and staff name, dashboard count equal to overdue + due today, no-show
  menu (no "scheduled" option), call-back follow-up linked to the missed
  visit and then shown as Booked once rebooked, the no-show still a no-show
  after rebooking, "0714 915" finding +254714915803; zero CSP violations
  and zero page errors.

### Deploying
Render runs the migration on start (`flask db upgrade && gunicorn …`,
confirmed on the live service). During the switch-over, while the old
version still serves and the migration has already run, completing a
follow-up through the old code would be refused by the new CHECK (it
doesn't set `completed_at`). The window is under a minute; retrying
after the deploy works. Until the API is live the frontend just shows no
Booked group and "Was due" dates. No new environment variables.

## 2026-11-30 — Next.js security upgrade and dev-tools fix

### Security
- **Next.js 16.3.4 → 16.4.6** (and `eslint-config-next` to match). 16.3.4
  was inside the range of several published advisories, three of them
  rated critical (remote code execution through the image optimizer with
  SVGs, through `next/og` images, and through `use cache` functions).
  ClinicFlow uses none of those features, so the practical exposure was
  low, but the upgrade is a minor release within 16 and closes them all.
- `npm audit fix` (no `--force`) for the remaining transitive advisories
  in `sharp`, `source-map-js`, `zod`, `brace-expansion` and `minimatch`.
  `npm audit` now reports 0 vulnerabilities.

### Fixed
- **A blank box covered the logo in local development.** The CSP blocked
  the `<style>` elements that Next.js's dev tools inject without a nonce,
  so the dev-tools button (normally a small "N" badge, bottom left)
  rendered unstyled at the top left of every page. In development only,
  `style-src` now allows inline styles (`lib/security-headers.ts`).
  Browsers ignore `'unsafe-inline'` when a nonce is present, so the dev
  policy drops the nonce instead. Production is unchanged and still
  requires the nonce. Earlier checks all used production builds, which
  is why this wasn't caught.
- `frontend/AGENTS.md` heading level, rewritten by Next.js 16.4's dev
  server; committed so `npm run dev` leaves the working tree clean.

### Verification
- Dev server: the logo is visible, the dev badge sits bottom left, and
  there are zero CSP violations (there were dozens).
- Production build on 16.4.6: `tsc` and `eslint .` clean; the full browser
  run (demo banner, patient columns, cancel confirmation, appointment
  edit, follow-up add / edit / remove, "Leave demo") passes with zero CSP
  violations and zero page errors; `check-security-headers.mjs` passes,
  and `style-src` still carries the per-request nonce.

### Deploying
Frontend only. No backend change, no migrations, no new environment
variables.

## 2026-11-29 — Frontend and UX fixes from the demo review

### Fixed
- **Cancelling an appointment took one click.** After the data-integrity
  change, an appointment whose only remaining move was "cancelled" showed
  "Cancelled" as its primary button. The status menu
  (`components/appointments/StatusMenu.tsx`) was rewritten: one primary
  action per row (Confirm, Mark completed, Rebook) that is never cancel,
  the rest in a "…" menu (`components/ui/ActionMenu.tsx`), and cancelling
  always asks first ("Keep appointment" / "Cancel appointment").
- **Raw enum values on screen** (`check_up`, `no_show`, "Scheduled" used
  as a button). All labels now come from `frontend/lib/labels.ts`; buttons
  use verbs ("Mark no-show", "Rebook").
- **A slow response could overwrite a newer one.** `useApi` let an earlier
  request finish last and replace the results of a later one (e.g. while
  changing filters quickly). Stale responses are now dropped, and
  `loading` is derived instead of set inside an effect.
- Pre-existing lint errors in `Greeting.tsx`, `SearchInput.tsx`, the
  patient page and `useApi.ts`; `eslint .` is now clean.

### Added
- **Edit appointments** from the appointments list and the patient page
  ("Edit details" in the row menu). Past rows on the patient page get
  actions too, so a morning visit still marked scheduled can be completed.
- **Follow-ups:** "Add follow-up" on the follow-ups page with a patient
  picker; on a patient, link a follow-up to a completed visit; edit the
  date and reason; remove an open one by mistake (`DELETE /follow-ups/:id`,
  refused with 422 for completed ones). Rows show a tap-to-call phone
  link and a relative due date ("In 3 days"), with the full date on hover.
  The summary reads "5 follow-ups need attention, for 4 patients."
- **Patient list** has column headings, age, last visit and next visit.
  The API adds `last_visit_at` / `next_visit_at` to each row from one
  grouped query (`patient_service.visit_summary`), scoped to the clinic.
- **Patient page** shows age beside the date of birth.
- **Tab titles** per page ("Patients · ClinicFlow", the patient's name on
  their record) instead of one title everywhere.
- **Demo clarity:** `user.is_demo` from the API; a banner on every page of
  a demo clinic; "Leave demo" with a confirmation instead of a silent sign
  out. Registration refuses `@clinicflow.example` addresses.
- **Privacy page** (`/privacy`, linked from the landing footer) stating
  what is stored, the single session cookie, no trackers, and that demo
  clinics are not yet deleted automatically.

### Decisions
- No delete button for appointments: cancelling keeps the visit in the
  patient's history. The API endpoint stays for test-data mistakes.
- "Recently completed" follow-ups show their due date, because there is
  no `completed_at` column yet (listed under known limitations).

### Verification
- Backend: 176 tests pass, 11 new in `tests/test_ux_support.py`
  (follow-up removal and clinic scoping, visit summary including no
  cross-clinic leak, `is_demo`, demo-domain registration refused).
- Frontend: `tsc` and `eslint .` clean; production build passes.
- Browser run against a local API: demo banner and titles, patient
  columns, cancel confirmation, appointment edit, follow-up add / edit /
  remove, call links, "Leave demo" confirmation, zero CSP violations and
  zero page errors.

### Deploying
No migrations and no new environment variables. Deploy the API first:
the frontend reads the new `is_demo`, `last_visit_at` and
`next_visit_at` fields, which an older API doesn't send.

## 2026-11-25 — Security headers and Content-Security-Policy

### Security

Neither the frontend nor the API sent any security headers, so pages
could be framed by another site (clickjacking), any injected script
would run, and API responses carrying patient data could be cached.

**Frontend (every page):**
- A strict **Content-Security-Policy** with a fresh nonce per request
  (`frontend/proxy.ts`, `frontend/lib/security-headers.ts`). Only scripts
  carrying the nonce run; no `'unsafe-inline'` scripts and no
  `'unsafe-eval'` in production. The page may only connect to its own
  origin, which is all it needs because the browser never calls the
  Flask API directly. Framing, plugins and foreign form targets are
  blocked. Inline style attributes are allowed, for the dashboard chart.
- `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `Permissions-Policy` (camera, microphone, location and similar denied)
  and `Cross-Origin-Opener-Policy: same-origin`, set in `next.config.ts`.
- `Cache-Control: no-store` on all `/api/*` routes.
- The root layout now renders every page per request (`await connection()`),
  because Next.js can only add the nonce while rendering. App pages were
  already dynamic; the landing and auth pages are now too.
- `proxy.ts` now runs on every page, not just protected ones, so every
  page gets the policy. Built assets and files are skipped.

**API (every response, errors included):** `Cache-Control: no-store`,
`X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src
'none'; frame-ancestors 'none'`, `X-Frame-Options: DENY`,
`Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`
(`backend/app/utils/security_headers.py`).

### Added

- `frontend/scripts/check-security-headers.mjs`: checks a running site's
  headers (landing page, login, a 404 and an API route), confirms the
  nonce changes per request, and exits non-zero on any problem. No
  dependencies. Run it after each deploy:
  `node frontend/scripts/check-security-headers.mjs https://clinicflow-mu-nine.vercel.app`

### Tests

- `backend/tests/test_security_headers.py`: 9 tests covering successful
  responses, 401, 404, validation errors, another clinic's record and
  CORS preflight. 8 fail without the change. 165 backend tests in total.
- Frontend, against a production build and the real API: the header
  script passes on every page. In Chrome, every page (landing, login,
  register, 404, dashboard, patients, a patient, appointments,
  follow-ups) loaded with zero CSP violations; the demo button, a modal
  and sign-out work; the dashboard chart renders. Every `<script>` tag on
  every page carries that request's nonce.
- Not tested locally: the real Google fonts (the test environment can't
  download them). `next/font` serves them from this origin, which the
  policy allows; check the browser console once after deploying.

### Not changed

- Vercel's preview-deployment toolbar is blocked by the CSP. See README,
  Known limitations.

### Deploying this change

Nothing extra: no migrations and no environment variables. After the
deploy, run the header check script against the live site and open the
browser console once to confirm there are no CSP errors.

## 2026-11-21 — Data integrity rules for appointments and follow-ups

### Fixed

Bugs reproduced on the live demo. Each request below was accepted
before this change:

| Bug | Now |
|---|---|
| A completed appointment could be rescheduled (moved to 2030) and its type changed | 422. Completed, cancelled and no-show appointments keep their date, time and type. Notes stay editable. |
| A completed follow-up could be reopened with `PATCH {"status": "upcoming"}` | 422. Status changes only through Complete; a completed follow-up is not reopened and its date is fixed. |
| A follow-up could link to another patient's appointment | 422 on `appointment_id`. |
| A follow-up dated 2020 and an appointment dated 2001 were accepted | 422. See the date rules below. |
| The same patient could be booked twice in the same slot | 409 when the same patient has another active appointment within 30 minutes. |

Date rules (`backend/app/services/scheduling_rules.py`):
- New bookings can start up to 1 hour ago (walk-ins) and up to 2 years ahead.
- Past visits can still be recorded as completed (back-entry), up to 5 years back.
- A visit can't be marked completed more than 1 hour before it starts, or a no-show before it starts.
- Follow-up dates run from today (with one day of tolerance for clinics behind UTC) to 2 years ahead.
- Completing a follow-up and booking the next visit applies the same rules, and a rejected booking now leaves the follow-up untouched (it is checked before anything changes).

### Changed (frontend)

- New `frontend/lib/scheduling.ts` mirrors the rules so the UI doesn't offer actions the API refuses.
- The status menu no longer offers Completed or No-show for a visit still in the future.
- Date pickers for booking, the next visit and follow-ups have a minimum date. The follow-up default date now uses the local date rather than UTC.
- The appointment form locks date and type for finished appointments and sends only the notes. The UI doesn't currently open this form for editing, so this takes effect once editing is added.

### Tests

- `backend/tests/test_scheduling_rules.py`: 39 tests, one group per rule, including each reproduced bug. 24 of them fail against the previous code; the other 15 check that legitimate actions still work.
- Existing tests used fixed dates (`2026-11-01`, `2026-12-01`) that were becoming past dates. Fixtures now use relative dates and build past state (an overdue follow-up, yesterday's visit) directly in the database, because the API now rightly refuses to create it.
- 156 backend tests in total, all passing.
- Verified end to end against a production build: all five original bugs are refused with clear messages, and the status menu offers Completed and No-show only for visits that have happened.

### Not changed

- Different patients at the same time are still allowed (a clinic can have several practitioners). See README, Known limitations.

### Deploying this change

Nothing extra: no migrations and no new environment variables.

## 2026-11-21 — Per-visitor rate limiting and CSRF protection

### Security

**Rate limits now apply per visitor, not to everyone at once.**
The browser never calls the API directly; every request comes from the
Next.js server on Vercel. Flask therefore saw only Vercel's shared outbound
IPs and keyed every rate limit on them. In practice "3 demos per hour per
IP" meant roughly three demos per hour for all visitors combined, and one
person could exhaust the login limit for everybody.

- The Next.js server now forwards the visitor's IP (`X-Client-IP`) with a
  shared secret (`X-Proxy-Secret`) on login, register, demo and proxied
  API calls (`frontend/lib/client-ip.ts`, `frontend/lib/backend.ts`).
- The API's limiter keys on that IP only when the secret matches, compared
  in constant time, and the value parses as an IP address. Otherwise it
  uses the connecting address as before, so forging the header gains
  nothing (`backend/app/utils/client_ip.py`, `backend/app/extensions.py`).
- New per-account login limit: 10 failed attempts per email per 15
  minutes across all IPs, to stop password guessing spread over many
  machines. Successful sign-ins are not counted
  (`backend/app/routes/auth.py`).
- Production refuses to start unless `PROXY_SHARED_SECRET` is set, at
  least 32 characters, not a placeholder, and different from the other
  secrets (`backend/app/config.py`).

**Cross-site requests to the app's own API routes are refused.**
The session cookie is `sameSite=lax`, which protects authenticated calls
but not the routes that *set* the cookie. Another site could auto-submit a
hidden form (even smuggling a JSON body as `text/plain`) to sign a visitor
into an attacker's account ("login CSRF"), start a demo session for them,
or sign them out. Only the data proxy checked the `Origin` header.

- `frontend/proxy.ts` now checks every state-changing request to `/api/*`
  and returns 403 unless its `Origin` matches the host the browser
  addressed. A missing or `null` Origin is refused. One central check
  means a route handler added later is covered automatically.
- The shared logic lives in `frontend/lib/origin.ts`; the data proxy route
  uses it as a second layer.
- The check compares the Origin's host with the `Host` /
  `X-Forwarded-Host` header rather than with `request.url`. The server
  rebuilds `request.url` from its own idea of its hostname (often
  `localhost`), which wrongly blocked legitimate requests in testing.

### Tests

- `backend/tests/test_rate_limiting.py` adds 18 tests (117 total, all
  passing). They cover IP resolution with and without the secret, forged
  and malformed headers, per-visitor demo limits, the per-account login
  limit, and the production boot checks. The per-visitor tests were
  confirmed to fail against the old configuration.
- Verified end to end against the real Flask API and a production build of
  the frontend. Cross-site login, register, demo, logout and proxy calls
  all return 403. Normal sign-up, sign-in, sign-out, the demo button and
  creating a patient all still work in a real browser. A visitor's 4th
  demo in an hour gets 429 while a different visitor still gets in.

### Docs

- README: new "Rate limiting behind a proxy" section, updated CSRF
  explanation, security table, environment variables, known limitations
  and deployment steps.
- `backend/.env.example`, `frontend/.env.example` and `render.yaml` list
  `PROXY_SHARED_SECRET`. `render.yaml` marks it `sync: false` because the
  value must match Vercel's.

### Deploying this change

Set `PROXY_SHARED_SECRET` **before** merging (see README, "Shared proxy
secret"):

1. Generate: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
2. Add it to the Render API service's environment.
3. Add the same value to the Vercel project's environment variables.

If Render deploys without it, the new version refuses to boot and Render
keeps the previous version serving. If only Vercel is missing it, the site
works but rate limits fall back to Vercel's shared IPs.

## 2026-11-21 — Error, loading and not-found screens

### Added

- `app/not-found.tsx`: 404 page for unknown URLs. Signed-in users are
  pointed to the dashboard; everyone else to the landing page.
- `app/error.tsx`: root error boundary for the landing and auth pages and
  for errors thrown by the app shell layout. Shows the error digest as a
  reference for matching server logs.
- `app/(app)/error.tsx`: in-app error boundary that keeps the navigation
  usable.
- `app/global-error.tsx`: last-resort boundary for root layout failures.
- `app/loading.tsx`: full-page loader shown while the app checks sign-in.
  Replaces a blank screen during the API's cold start; a "server is waking
  up" hint appears after 5 seconds, using a CSS delay so it works before
  JavaScript loads.
- `app/(app)/loading.tsx`: in-shell page skeleton between navigations.
- `components/ui/StatusScreen.tsx`: shared layout for these screens.
