<p align="center">
  <img src="brand/trimora-logo.png" alt="Trimora" width="360">
</p>

# Trimora: barbershop booking

Website and booking system for a single barbershop. Customers choose a
service, a barber and a time, enter their contact details and get an instant
confirmation by email. **There is no online payment: customers pay at the shop
after their appointment.** Staff run the schedule from the Django admin.

- **Website:** home page, services and prices, team, gallery, reviews, opening
  hours, location, FAQ, privacy notice and booking policy.
- **Booking in six steps:** service → barber (or "any available") → date and
  time → contact details → review → confirmation, with a calendar file to download.
- **Real availability:** times account for opening hours, each barber's hours
  and breaks, holidays, absences, existing appointments and service length.
  The same time can never be booked twice.
- **Staff admin:** appointments (create, reschedule, cancel, mark completed or
  no-show), services and prices, barbers and photos, working hours, time off,
  closures and business details.
- **Barber logins:** each barber can sign in and see their own schedule: who
  is booked, on which day and at what time, and nobody else's appointments.
- **Customer accounts (optional):** customers can create an account with
  their email and a password. Logged in, the booking form fills in their
  details, and **My account** lists their upcoming and past appointments and
  lets them change their details or password, or delete their account. Booking
  without an account works exactly as before.

## Screenshots

![Home page: "Sharp cuts. Quiet confidence." with buttons to book an appointment or see services and prices](docs/screenshots/home.jpg)

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/screenshots/services.jpg" alt="Services and prices page with photos, durations and prices"><br><sub>Services and prices</sub></td>
    <td width="50%" align="center"><img src="docs/screenshots/barbers.jpg" alt="Meet your barbers page with a barber's photo, specialties and services"><br><sub>The team</sub></td>
  </tr>
</table>

**Booking an appointment**

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/screenshots/booking-1-service.png" alt="Booking step 1: choose a service"><br><sub>1. Choose a service</sub></td>
    <td width="50%" align="center"><img src="docs/screenshots/booking-2-barber.png" alt="Booking step 2: choose a barber or any available barber"><br><sub>2. Choose a barber, or any available one</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="docs/screenshots/booking-3-time.png" alt="Booking step 3: pick a date in the calendar and a free time"><br><sub>3. Pick a date and a free time</sub></td>
    <td width="50%" align="center"><img src="docs/screenshots/booking-4-details.png" alt="Booking step 4: contact details, filled in for a logged-in customer"><br><sub>4. Your details, filled in when logged in</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/confirmation-email.png" alt="Confirmation email with the booking reference, appointment details and the shop's address" width="420"><br>
  <sub>The confirmation email</sub>
</p>

## Contents

1. [Quick start](#quick-start)
2. [Architecture](#architecture)
3. [Configuration](#configuration)
4. [Running the shop: the admin](#running-the-shop-the-admin)
5. [How booking works](#how-booking-works)
6. [API](#api)
7. [Email](#email)
8. [Security and privacy](#security-and-privacy)
9. [Tests and CI](#tests-and-ci)
10. [Testing on a phone](#testing-on-a-phone)
11. [Development without Docker](#development-without-docker)
12. [Production deployment](#production-deployment)
13. [Backups and data retention](#backups-and-data-retention)
14. [Customising content](#customising-content)
15. [Troubleshooting](#troubleshooting)

## Quick start

Requirements: [Docker](https://docs.docker.com/get-docker/) with Compose v2.24 or newer.

```bash
docker compose up --build
```

The first start migrates the database and loads demo data (5 services,
4 barbers, sample appointments). No `.env` file is needed for development.

| What | Where |
| --- | --- |
| Website | http://localhost:5173 |
| Admin | http://localhost:5173/admin/ (user `admin`, password `trimora-dev-password`) |
| A barber's own schedule | http://localhost:5173/admin/ (user `marco`, `liam`, `yasmine` or `noah`, password `trimora-dev-password`) |
| A customer account | http://localhost:5173/account/login (email `customer@trimora.example`, password `trimora-dev-password`) |
| API | http://localhost:8000/api/v1/ (port 8000 serves only the API and admin, not the website) |
| Database | `localhost:5433`, with user, password and database all `trimora` (for TablePlus, DBeaver and similar apps) |

Confirmation emails are printed to the backend log instead of being sent:

```bash
docker compose logs -f backend
```

For live code reload, run `docker compose watch` instead: it syncs code
changes into the containers (Vite hot reload, Django auto-reload) and rebuilds
when dependencies change.

Useful commands:

```bash
docker compose exec backend pytest                              # backend tests
docker compose exec backend python manage.py seed_demo --reset  # fresh demo data
docker compose exec db psql -U trimora                          # database shell
docker compose down -v                                          # stop and DELETE all local data
```

## Architecture

A small, modular monolith: one Django backend, one React frontend, one
PostgreSQL database.

```
                    ┌──────────────── production ────────────────┐
Browser ── HTTPS ──▶│ Caddy ──▶ nginx ──┬─▶ React site (static)  │
                    │ (TLS)             ├─▶ /media  (uploaded images)
                    │                   └─▶ /api, admin, /static ─▶ Gunicorn + Django ──▶ PostgreSQL
                    └──────────────────────────────────────────────────────┬──────────┘
                                                                           └──▶ Resend (email)
```

| Part | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, shadcn/ui (Radix), Motion, React Router, TanStack Query, React Hook Form, Zod, React DayPicker, Lucide |
| Backend | Python 3.13, Django 5.2 LTS, Django REST Framework, Django Admin, Gunicorn, WhiteNoise |
| Database | PostgreSQL 17 (range exclusion constraint against double bookings) |
| Email | Resend over its HTTPS API; Django's console backend in development |
| Delivery | Docker, Docker Compose, Caddy (automatic HTTPS), nginx, GitHub Actions |

There is deliberately no Redis, Celery or message queue. Rate limits and admin
login lockouts use Django's database cache, and the confirmation email is sent
right after the booking is committed.

```
backend/
  config/            settings, URLs, WSGI
  apps/core/         business settings and opening hours, admin site, security helpers
  apps/catalog/      services and barbers
  apps/scheduling/   appointments, working hours, time off, availability engine, booking
  apps/notifications/  confirmation emails (Resend backend)
  apps/accounts/     optional customer accounts: sign-up, log-in, password reset
  tests/             pytest suite
frontend/
  src/pages/         one component per page
  src/components/    layout, home sections, booking steps, UI primitives
  src/lib/           API client, queries, formatting, validation, site content
  nginx/             production web server configuration
brand/               master logo and logo exports
deploy/Caddyfile     HTTPS proxy configuration
scripts/             backup, restore and logo generation scripts
```

## Configuration

All settings come from environment variables. Copy the template and edit it:

```bash
cp .env.example .env
```

Development needs none of them. The main ones for production:

| Variable | Purpose |
| --- | --- |
| `DOMAIN` | Public domain; Caddy gets its HTTPS certificate for it |
| `DJANGO_SECRET_KEY` | Long random secret. Production refuses to start with a weak one |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Your domain (`trimora.example.com`, `https://trimora.example.com`) |
| `DJANGO_ADMIN_URL` | Admin path, e.g. `staff-7f3k2/`. Pick one that is hard to guess |
| `STAFF_LOGIN_LINK` | `true` (default) puts a **Staff login** link to the admin in the website's footer. That shows the admin path to every visitor; set `false` to hide it |
| `POSTGRES_PASSWORD` | Database password |
| `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` | Email delivery (see [Email](#email)) |
| `BUSINESS_TIMEZONE` | Default `Europe/Brussels` |
| `NUM_PROXIES` | Reverse proxies in front of Django (2 for the included stack) |
| `DJANGO_SUPERUSER_*` | Creates the first administrator on start-up if it doesn't exist |

`.env.example` documents every variable, including rate limits and admin
lockout settings. Secrets live only in `.env` on the server, never in the
frontend or in git.

## Running the shop: the admin

Log in at `/<DJANGO_ADMIN_URL>` (`/admin/` in development).

| Task | Where |
| --- | --- |
| Today's and upcoming bookings | **Appointments**: filter by date, barber, service or status; search by reference, name, email or phone |
| Add a phone or walk-in booking | **Appointments → Add**. The same availability rules apply. Tick "Email the customer" to send a confirmation |
| Reschedule | Open the appointment and change the barber, service or start time. It is re-checked against the schedule |
| Cancel, complete, no-show | Select appointments → choose the action. Cancelled times become bookable again |
| Prices, durations, descriptions, photos | **Services**. Deactivate a service to hide it without losing history |
| Team | **Barbers**: photo, bio, specialties, services offered, working hours and upcoming time off |
| Breaks, holidays, absences | **Blocked time**: for one barber, or leave the barber empty to close the whole shop |
| Opening hours, address, contact, booking rules | **Business settings** |
| One barber's week, day by day | **My schedule** (top right), for accounts linked to a barber |
| Customers who signed up on the website | **Customer accounts** (superusers): look one up, see how many bookings it has, correct its details or delete it |

Past appointments keep the price and duration they were booked at, even if
the service changes later.

**Staff accounts.** Give receptionists a staff account in the **Front desk**
group (created automatically). They can manage appointments, working hours
and time off, but cannot change prices, users or business settings. Only
superusers can delete appointments or anonymise customer data.

**Barber accounts.** To let a barber see their own schedule: add a user under
**Users** with *Staff status* ticked and the **Barber** group (created
automatically), then open that barber under **Barbers** and choose the account
as **Staff login**. When they sign in they land on **My schedule**: the next
seven days, with each customer's name, time, service, length, phone number and
notes. They can browse other weeks and open an appointment to read it, but
only their own appointments, and they cannot change anything. A barber
account that is not linked yet sees no appointments at all. Barbers who also
work the front desk can be in both groups and then see everyone's bookings.
In development, `seed_demo` creates a login for each demo barber (see
[Quick start](#quick-start)); it never does so when `DEBUG` is off.

The admin login locks an IP address for 15 minutes after 5 failed attempts.

**Finding the admin.** The website's footer and its customer log-in page link
to the staff login (the admin), so staff and barbers don't need to remember
its address. Set `STAFF_LOGIN_LINK=false` in `.env` and rebuild to hide those
links if you'd rather keep the admin's path private. Staff accounts can't log
in through the customers' log-in page.

**Customer accounts.** Customers sign up on the website with their name,
email, phone and a password (12+ characters, the same rules as staff). Bookings
they make while logged in are linked to their account and listed on **My
account**; bookings made as a guest, even with the same email address, are
not, so nobody can read someone else's bookings by signing up with their
address. Customers reset a forgotten password themselves with an emailed link
(valid for one hour), and change it with **Change password** on My account. Under **Customer accounts** you can look an account up,
correct its name, email (also the log-in) or phone, or delete it, for
example after an erasure request: its appointments stay in the schedule, with
the details given when booking. Customers can do both themselves under **My
account → Edit details**: changing the email address (their log-in) or
deleting the account asks for their password. Deleting doesn't cancel upcoming
appointments; the page tells them so.

## How booking works

**Availability** (`apps/scheduling/availability.py`). For each barber who
offers the service and works that day, the engine takes the shop's opening
hours intersected with the barber's working hours. It then removes the
barber's break, blocked time (theirs and shop-wide closures) and existing
appointments. Start times are offered on a 15-minute grid wherever the whole
service fits. Times inside the minimum notice period (default 60 minutes) or
beyond the booking window (default 60 days) are not offered.

**No double bookings.** A booking is validated again inside a database
transaction, immediately before it is saved, with the barbers' rows locked.
PostgreSQL also enforces an exclusion constraint so that no two active
appointments of the same barber can overlap. If someone else takes the time
first, the customer gets a clear message ("Sorry, this time slot is no longer
available…") and is taken back to pick another time.

**Duplicates and retries.** Each booking attempt carries an idempotency key, so
a double click or a retry after a network error returns the original booking
instead of creating a second one.

**Time zones.** Everything is stored in UTC and shown in the shop's time zone
(Europe/Brussels), including across daylight-saving changes.

**Statuses.** `CONFIRMED` → `COMPLETED`, `CANCELLED` or `NO_SHOW`. Online
bookings are confirmed immediately; there is no payment status.

**Accounts.** A logged-in customer's booking goes through exactly the same
steps and checks, with their saved details already in the form, and is linked
to their account. Customers who aren't logged in can log in from the details
step and come straight back to their booking.

## API

Base path `/api/v1/`. Public and read-only, except for creating a booking and
the customer account endpoints. No endpoint lists or exposes appointments or
customer details, except a logged-in customer's own.

| Method | Path | Description |
| --- | --- | --- |
| GET | `/` | Index of these endpoints (also at the server root) |
| GET | `/services/` | Active services |
| GET | `/services/{id}/` | One service |
| GET | `/barbers/?service={id}` | Active barbers, optionally only those offering a service |
| GET | `/barbers/{id}/` | One barber |
| GET | `/barbers/{id}/availability/?service={id}&date=YYYY-MM-DD` | Free start times for one barber |
| GET | `/availability/?service={id}&date=YYYY-MM-DD` | Free start times across all eligible barbers |
| POST | `/appointments/` | Create a booking; returns the confirmation |
| GET | `/business/settings/` | Name, address, contact, opening hours, booking rules |
| GET | `/account/session/` | The logged-in customer (or `null`), with a CSRF token when logged in |
| GET | `/account/csrf/` | A CSRF token for the account forms |
| POST | `/account/register/` | Create a customer account and log in |
| POST | `/account/login/`, `/account/logout/` | Log in or out (customers only; staff use the admin) |
| GET | `/account/appointments/` | The logged-in customer's own appointments: `upcoming` and `past` |
| PUT | `/account/profile/` | Change `name`, `email` and `phone`; a new email also needs `current_password` |
| POST | `/account/password/` | Change the password (`current_password`, `new_password`); other sessions are logged out |
| POST | `/account/delete/` | Delete the account (with `password`) and log out; its appointments stay, unlinked |
| POST | `/account/password-reset/` | Email a password reset link (same answer whether or not the account exists) |
| POST | `/account/password-reset/confirm/` | Set a new password with the link's `uid` and `token`, and log in |
| GET | `/api/health/` | Health check (used by Docker) |

Errors always have the same shape:

```json
{ "error": { "code": "slot_unavailable", "message": "Sorry, this time slot is no longer available. Please choose another time.", "fields": {} } }
```

Common codes: `validation_error` (400), `slot_unavailable`, `duplicate_booking`
and `idempotency_conflict` (409), `rate_limited` (429, with `Retry-After`).
Account codes: `invalid_credentials` and `invalid_reset_link` (400),
`not_authenticated` and `csrf_failed` (403), `login_locked` (429).

The account endpoints use Django's session cookie, so they only work when the
website and the API share an origin (as in every setup supplied here). Posts
from a logged-in customer, and every account form, must send the CSRF token in
an `X-CSRFToken` header. The CSRF cookie is HttpOnly, so the website gets the
token from `/account/session/`, `/account/csrf/` and the log-in responses.

## Email

The confirmation email includes the booking reference, service, barber, date
and time, duration, the amount to pay at the shop, the address and how to
cancel or reschedule.

- **Development:** with no `RESEND_API_KEY`, emails are printed to the backend log.
- **Production:** create an API key at [resend.com](https://resend.com),
  [verify your sending domain](https://resend.com/docs/dashboard/domains/introduction),
  and set `RESEND_API_KEY` and `DEFAULT_FROM_EMAIL` (an address on that domain).

Emails are sent only after the booking is saved. If sending fails, the
booking still stands. The failure is logged and shown on the appointment in
the admin, where **Resend confirmation email** retries it.

## Security and privacy

- All input is validated on the server (DRF serializers, model constraints),
  and in the browser for fast feedback. The ORM is used throughout, never raw SQL.
- React escapes all output. The production site sends a strict
  Content-Security-Policy, and `X-Frame-Options`, `nosniff`, a referrer
  policy and HSTS.
- The public API is anonymous and accepts JSON only; the browser sends it no
  cookies, except to the account endpoints and with a booking (so a logged-in
  customer's booking joins their account). A staff login to the admin in the
  same browser is ignored there. CORS is closed by default. The admin and
  customer accounts use Django sessions with CSRF protection (also on the
  log-in and sign-up forms), secure HttpOnly cookies, Scrypt password hashing,
  passwords of at least 12 characters and login lockout (separate for
  customers and staff).
- Logging in and resetting a password don't reveal whether an email address
  has an account: a wrong email and a wrong password get the same message, and
  a reset request gets the same answer either way. (Signing up does say that an
  account already exists, as most sites do, so people know to log in instead.)
  Reset links work once,
  for one hour, carry their token after `#` (so it never reaches server logs),
  and at most one is emailed per address every two minutes. Staff passwords
  can't be reset from the website. Changing the password or email address, or
  deleting the account, asks for the current password, and wrong guesses count
  towards the log-in lockout. A new password logs the account out everywhere
  else and cancels any reset link already sent.
- Per-IP rate limits on every public endpoint, and stricter ones on bookings
  (3 per minute, 15 per hour); a hidden honeypot field catches simple bots.
- Uploads must be real JPEG, PNG or WebP images of at most 5 MB. They get
  random file names, and only image files are served from `/media/`. Every
  uploaded photo is turned upright, scaled down to at most 1600 px, stripped
  of camera metadata (including GPS location) and saved as WebP, so a photo
  straight from a phone doesn't slow the site down or reveal where it was
  taken.
- HTTPS is required in production (Caddy, automatic certificates). Production
  settings refuse to start with `DEBUG` on or a weak secret key.
- Containers run as non-root users. In production the database sits on an
  internal network with no internet access and is never published. The
  development stack exposes it on `127.0.0.1:5433` only.
- **GDPR:** bookings collect only name, email, phone and optional notes, and
  need no account. Customers must acknowledge the privacy notice, also when
  they create an account. Personal details are anonymised after the retention
  period (default 730 days), and accounts nobody has logged in to for that long
  are deleted (see [Backups and data retention](#backups-and-data-retention)).
  Visitors who never log in get no cookies at all; logged-in customers get two
  strictly necessary ones (session and CSRF). Fonts are self-hosted, so the
  site contacts no third parties. Adapt the privacy notice
  (`frontend/src/pages/LegalPages.tsx`) to your business before going live.

## Tests and CI

```bash
# Backend: needs PostgreSQL (the exclusion constraint is part of what is tested)
cd backend && pytest

# Frontend
cd frontend && npm test
```

The backend suite (278 tests) covers the availability engine, booking rules,
concurrent double-booking attempts, API validation and errors, email
delivery and failure, admin permissions and actions, rate limiting,
anonymisation, upload validation, photo optimisation, what barber
accounts can see, and customer accounts (sign-up, log-in and lockout, CSRF,
own bookings only, password reset and change, editing details, deleting the
account, retention). The frontend suite (84 tests)
covers formatting and time zones, form validation, the API client (including
the login cookie and CSRF token), the full booking flow in the browser,
including a time taken by someone else and server-side errors, and logging
in, signing up, booking while logged in, resetting and changing a password,
editing details and deleting the account.

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull
request: Django checks, migration check, backend tests against PostgreSQL,
production settings check; frontend lint, type-check, tests and build; then
it builds both production Docker images and checks the nginx configuration.

## Testing on a phone

The phone and this computer must be on the same Wi-Fi network.

1. Find the computer's local IP address. On macOS: `ipconfig getifaddr en0`
   (for example `192.168.1.20`).
2. Put it in `.env` as `DEV_LAN_HOSTS=192.168.1.20`, then run
   `docker compose up -d`. Django only answers to host names it knows, and
   this adds that address in development.
3. On the phone, open `http://192.168.1.20:5173`. If macOS asks whether to
   accept incoming connections, allow it.

The development server sends many small unbundled files, so it feels slower
on a phone than the real site. To try the production build instead (same
backend, port 4173):

```bash
cd frontend && npm run build && npx vite preview --host
```

and open `http://192.168.1.20:4173`. Home-network IPs can change; if the phone
gets "Bad Request (400)", check the IP again and update `DEV_LAN_HOSTS`.

To measure speed, open the site in desktop Chrome, then DevTools →
Lighthouse → Mobile. The production build was measured on a simulated
mid-range phone (4× slower CPU, slow 4G): no layout shift on any page, no
blocked main thread, smooth scrolling, and about 0.7 MB to show the home page.

## Development without Docker

Requires Python 3.13, Node.js 20.19+ (24 recommended) and PostgreSQL 14+.

```bash
# Backend: http://localhost:8000
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export POSTGRES_HOST=localhost POSTGRES_USER=trimora POSTGRES_PASSWORD=trimora POSTGRES_DB=trimora
python manage.py migrate && python manage.py createcachetable
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver

# Frontend: http://localhost:5173 (proxies /api, /admin, /static, /media to :8000)
cd frontend
npm install
npm run dev
```

The database user needs permission to create databases for the test suite,
and to create the `btree_gist` extension (the first migration installs it).

## Production deployment

Any Linux server with Docker works (1 vCPU and 1 GB RAM is plenty for one shop).

1. Point your domain's DNS (A/AAAA records) at the server. Open ports 80 and 443.
2. Copy the project to the server and create the configuration:
   ```bash
   cp .env.example .env
   nano .env   # fill in every value marked REQUIRED
   ```
   Generate secrets with `python3 -c "import secrets; print(secrets.token_urlsafe(64))"`.
3. Start the stack:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
   Migrations run automatically. Caddy obtains the HTTPS certificate on the
   first request.
4. Create the first administrator: set `DJANGO_SUPERUSER_*` in `.env` before
   step 3 (then remove the password from `.env`), or run
   `docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser`.
5. In the admin, fill in **Business settings**, then add your services,
   barbers (with photos), working hours and closures.
6. Make a test booking, and check the email arrives.

**Updating:** `git pull && docker compose -f docker-compose.prod.yml up -d --build`.
**Logs:** `docker compose -f docker-compose.prod.yml logs -f backend`.

If HTTPS is already handled by your host or a load balancer, remove the
`proxy` service, publish the `frontend` service's port 8080 instead, and set
`NUM_PROXIES` to the number of proxies in front of nginx plus one.

## Backups and data retention

```bash
scripts/backup.sh               # database + uploaded images into ./backups
scripts/restore.sh backups/trimora-db-<stamp>.dump backups/trimora-media-<stamp>.tar.gz
```

Backups older than `BACKUP_RETENTION_DAYS` (default 14) are deleted. They
contain customer data: keep a copy off the server (encrypted storage) and test
a restore now and then. Both scripts target the production stack; set
`COMPOSE_FILE=docker-compose.yml` to use them in development.

Personal details of past appointments are anonymised after
**Business settings → Data retention days**, and customer accounts nobody has
logged in to for that long are deleted (unless they have an upcoming
appointment; their past appointments stay, anonymised in due course). Schedule
it with cron, together with the backup:

```cron
15 3 * * *  cd /srv/trimora && scripts/backup.sh >> backups/backup.log 2>&1
30 3 * * *  cd /srv/trimora && docker compose -f docker-compose.prod.yml exec -T backend python manage.py purge_customer_data
```

`purge_customer_data --dry-run` shows how many would be anonymised and
deleted. Superusers can also anonymise individual appointments and delete
customer accounts from the admin, for example to answer an erasure request.

## Customising content

| Content | Where |
| --- | --- |
| Services, prices, barbers, photos, hours, address, social links | Django admin (no code changes) |
| Site photos (hero, gallery, interior) | `frontend/public/images/` (keep the file names), then run `backend/.venv/bin/python scripts/build_responsive_images.py` to make the smaller copies phones download |
| Reviews, gallery captions, FAQ, "established" year | `frontend/src/lib/content.ts` |
| Privacy notice and booking policy text | `frontend/src/pages/LegalPages.tsx` |
| Logo | Replace `brand/trimora-logo.png`, then run `backend/.venv/bin/python scripts/build_brand_assets.py` |
| Colours and fonts | `frontend/src/index.css` (`@theme` tokens) |

> **Before launch:** the demo photos come from Unsplash, and the reviews in
> `content.ts` are placeholders. Replace them with your own photos and real
> customer reviews.

Photos uploaded in the admin are optimised automatically. Photos stored
before that existed can be converted once with
`docker compose exec backend python manage.py optimize_media` (add
`--dry-run` to see what would change).

The logo script generates the site's cream-and-gold logo for dark
backgrounds, the favicons, the admin header mark, and print-ready PNGs for
light and dark backgrounds in `brand/`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `port is already allocated` | Another program uses 5173, 8000 or 5433. Set `FRONTEND_PORT`, `BACKEND_PORT` or `DB_PORT` in `.env` |
| Backend keeps waiting for the database | Check `POSTGRES_*` values. Changing the password after the first start doesn't change it inside the existing volume; use `docker compose down -v` in development to start fresh |
| No times offered on a day | Check the shop's opening hours, the barber's working hours and blocked time for that day, and the minimum notice period |
| Emails not arriving | Look for `Confirmation email FAILED` or `Password reset email FAILED` in the backend log. Check the API key and that the sender's domain is verified in Resend (a Resend key in test mode only delivers to your own Resend address) |
| Admin returns 403 "CSRF verification failed" | `DJANGO_CSRF_TRUSTED_ORIGINS` must contain `https://your-domain` |
| Phone can't open the site | Same Wi-Fi as the computer? Use `http://`, not `https://`, and the computer's current IP. "Bad Request (400)" means `DEV_LAN_HOSTS` in `.env` has an old IP. See [Testing on a phone](#testing-on-a-phone) |
| Rate limits hit everyone at once | `NUM_PROXIES` doesn't match the number of proxies in front of Django |
