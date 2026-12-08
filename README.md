# Pawnify - Pawnshop Management System

A web-based pawnshop management system that centralizes customer information, pawned-item records, loan transactions, and payment histories for a single pawnshop.

**Live Deployment:** https://pawnify-pelone-kimberlykate-g08.onrender.com  
**Repository:** https://github.com/kimberlykatepelone18-ui/Pawnify-Pelone-KimberlyKate-G08

---

## Core Feature: Pawn Transaction Processing
Item appraisal, loan release, and payment/redemption, built as a full vertical slice (database, backend, frontend).

1. An **appraiser** records a customer's item with its description, condition, and estimated value.
2. A **cashier** releases a loan against an appraised item. The system enforces a maximum loan of 70% of the appraised value, then computes interest, total payable, and the maturity date.
3. A **cashier** (or **admin**) records full loan payoff payments, marking the loan as paid and the pawned item as redeemed.
4. A **customer** can view their own items, loans, and payment status. An **admin** can view and manage all records.

## Roles and Access
| Role | Access |
|---|---|
| Admin | View and manage all items, loans, and payments; manage employee accounts |
| Appraiser | Create, view, edit, and delete their own appraisals |
| Cashier | View all items; create, edit, and cancel loans; record loan payoff payments |
| Customer | View their own items and loans (read-only) |

Customers register at `/register/`. Appraiser and Cashier accounts are created by the admin in `/admin/`.

## Test Accounts (Deployed Site)
> Update the table below with the exact test usernames and passwords created on the deployed database before merging.

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `123456789` |
| Appraiser | `yannie` | `Kim112725` |
| Cashier | `marie` | `Gerda2017` |
| Customer | `kimberlykate` | `Dayan123` |

## Standard Features
Registration, login/logout, role-based dashboards, user profile, and custom 404/500 error pages.

## Tech Stack
Django 6.1.3 (full stack with templates), PostgreSQL via Supabase, Bootstrap 5 with a custom sage green theme, Gunicorn, and WhiteNoise.

---

## Local Setup
1. Clone the repository
   ```bash
   git clone https://github.com/kimberlykatepelone18-ui/Pawnify-Pelone-KimberlyKate-G08.git
   cd Pawnify-Pelone-KimberlyKate-G08
   ```
2. Create and activate a virtual environment
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your Supabase credentials
5. Run migrations and create an admin account
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```
6. Start the server
   ```bash
   python manage.py runserver
   ```
7. Open http://127.0.0.1:8000/

## Creating Staff Accounts
Log in to `/admin/`, open **Accounts > Users > Add user**, and choose the Appraiser or Cashier role.

---

## Deployment Steps (Render + Supabase)
1. **Production configuration (`deploy/production-settings`):**
   - Added `gunicorn` and `whitenoise` to `requirements.txt`.
   - Configured `WhiteNoiseMiddleware`, `STATIC_ROOT`, `STORAGES` (`CompressedManifestStaticFilesStorage`), and `CSRF_TRUSTED_ORIGINS` in `config/settings.py`.
   - Merged `deploy/production-settings` → `develop` → `main` via Pull Requests.
2. **Hosted PostgreSQL (Supabase):**
   - Created a Supabase project and obtained the Session Pooler connection details (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, with `DB_SSLMODE=require`).
3. **Web Service (Render):**
   - Created a Render Web Service connected to the `main` branch.
   - **Build Command:** `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate`
   - **Start Command:** `gunicorn config.wsgi:application`
   - **Environment Variables:** Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=pawnify-pelone-kimberlykate-g08.onrender.com`, `CSRF_TRUSTED_ORIGINS=https://pawnify-pelone-kimberlykate-g08.onrender.com`, and the Supabase `DB_*` variables.
4. **Verification:**
   - Verified HTTPS access, static assets, custom 404 page, and end-to-end login and pawn transaction flows in an incognito browser window.

---

## Branching
`main` holds stable releases, `develop` is the integration branch, and work is developed on `feature/<name>`, `fix/<issue>`, `deploy/<task>`, and `docs/<topic>` branches before merging via Pull Requests.

## Author
Pelone, Kimberly Kate - G08
