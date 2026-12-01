# Pawnify - Pawnshop Management System

A web-based pawnshop management system that centralizes customer information, pawned-item records, loan transactions, and payment histories for a single pawnshop.

## Core Feature: Pawn Transaction Processing
Item appraisal and loan release, built as a full vertical slice (database, backend, frontend).

1. An **appraiser** records a customer's item with its description, condition, and estimated value.
2. A **cashier** releases a loan against an appraised item. The system enforces a maximum loan of 70% of the appraised value, then computes interest, total payable, and the maturity date.
3. A **customer** can view their own items and loans. An **admin** can view and manage all records.

## Roles and Access
| Role | Access |
|---|---|
| Admin | View and manage all items and loans, manage employee accounts |
| Appraiser | Create, view, edit, and delete their own appraisals |
| Cashier | View all items, create, edit, and cancel loans |
| Customer | View their own items and loans (read-only) |

Customers register at `/register/`. Appraiser and Cashier accounts are created by the admin in `/admin/`.

## Standard Features
Registration, login/logout, role-based dashboards, and user profile.

## Tech Stack
Django (full stack with templates), PostgreSQL via Supabase, Bootstrap 5 with a custom sage green theme.

## Setup
1. Clone the repository
   ```bash
   git clone https://github.com/<kimberlykatepelone18-ui>/<Pawnify-Pelone-KimberlyKate-G08>.git
   cd <Pawnify-Pelone-KimberlyKate-G08>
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

## Branching
`main` holds stable releases, `develop` is the integration branch, and each feature is built on a `feature/<name>` branch.

## Author
[Pelone, Kimberly Kate] - [G08]
