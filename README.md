# Laptop Handover / Takeover App

A simple Flask + SQLite app for tracking laptop handover/takeover records
(based on the Primitek Group paper form).

## Setup

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000 in your browser.

The SQLite database (`handover.db`) is created automatically on first run.

## Features
- User login system (username + password, hashed with Werkzeug's `generate_password_hash`)
- All record pages require login; unauthenticated visitors are redirected to `/login`
- Self-service registration at `/register` — anyone with the link can create an account.
  If you want to lock this down to specific people, either remove/disable the
  `/register` route once accounts are created, or add an invite-code check.
- Add a new handover/takeover record (item, brand, specs, serial numbers, receiver, previous users, remarks, signatures, date)
- View a list of all records with search (by item, brand, serial no., receiver)
- View, edit, or delete an individual record

## Security notes before deploying beyond your own machine
- Set a real `SECRET_KEY` environment variable (don't use the default placeholder in `app.py`) — this key signs the login session.
- Serve over HTTPS in production so login credentials aren't sent in plaintext.
- This is a simple single-role login (no admin/permission levels) — anyone who registers can view/edit/delete all records.

## File structure
```
app.py              Flask app + routes + DB logic + auth
templates/
  base.html          Shared layout/styling, login status in header
  login.html         Login form
  register.html      Registration form
  index.html         Record list + search
  form.html          Add/edit form
  view.html          Single record detail view
requirements.txt
handover.db          Created automatically (SQLite; stores users + records)
```
