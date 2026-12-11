# Roadwise — Vehicle Rental Management System

MCA academic project based on Ankita Jadhav's Vehicle Rental System synopsis (2026–2028). Django server-rendered website, SQLite3 database, HTML, CSS and vanilla JavaScript. No Node.js, external database, API keys or paid services required.

## 1. Quick start (Windows)

Install Python 3.11–3.13 (Python 3.12 recommended) and make sure Python Launcher (`py`) is available. Extract the ZIP and open the `VehicleRentalSystem` folder. Double-click `setup.bat` (or execute it from CMD), then `start.bat`. First setup requires internet to install Django and Pillow. Open http://127.0.0.1:8000/ in a browser.

Manual commands in Windows CMD / PowerShell (no activation required):

```text
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py createsuperuser
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py runserver
```

Git Bash on Windows:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Linux/macOS: `bash setup.sh` then `bash start.sh`. Stop the server using Ctrl+C. The database `db.sqlite3` is generated automatically by `migrate` in the project folder. Setup starts with an empty fleet. Register actual owner/customer accounts and approve actual vehicle listings. Optional seed commands remain available only when explicitly invoked for development/testing.

## 2. Optional local demonstration accounts (not created by setup)

| Role | Username | Password |
|---|---|---|
| Administrator | demo_admin | RoadwiseAdmin!26 |
| Customer | demo_customer | RoadwiseCustomer!26 |

Accounts are created only with `seed_demo --accounts` and only in DEBUG mode. Never expose these known demonstration passwords publicly. To create your own admin, use `python manage.py createsuperuser`. Use the website registration page for ordinary accounts.

## 3. Application routes

- `/` — home, quick search and featured vehicles
- `/vehicles/` — searchable fleet, price sorting and date availability
- `/register/`, `/accounts/login/` — account registration and login
- `/bookings/` — current and past booking requests, details, cancellations and support
- `/profile/` — contact details and optional licence field
- `/manage/` — custom administrator dashboard, CRUD, bookings, customer list, support and CSV report
- `/admin/` — Django built-in administration for technical record inspection and user management; booking/payment/support mutations are read-only here to protect business rules

## 4. Demonstrate the project end to end

1. Register a customer account. Register an owner account and submit an actual vehicle for administrator approval.
2. Filter cars, bikes or scooters. Choose a future pickup and return date.
3. View vehicle details and check availability. Select dates and submit a booking.
4. Open My bookings: status is Pending, a reference and price snapshot are recorded.
5. In another browser profile or private window, sign in as your administrator, open Manage > Bookings, open the pending reservation, and confirm it.
6. Refresh the customer booking page: status is Confirmed. Admin may record an offline payment after confirmation. No payment gateway or real transaction occurs.
7. Attempt a second overlapping reservation for the same vehicle: it must be unavailable. Rejecting/cancelling a request releases the dates; the customer can cancel before pickup. Completion is allowed after the inclusive return date.
8. In admin, add or edit a vehicle, upload a JPG/PNG image, update rates, remove a vehicle, view registered customers and download CSV. Vehicles with booking history are archived rather than deleted.
9. As customer, open a booking and submit a support request; as admin, respond and resolve it. Refresh customer details to see the response.

## 5. Technology and architecture

| Layer | Implementation |
|---|---|
| Backend | Python + Django 5.2 LTS (5.2.x dependency range) |
| Database | SQLite3 via Django ORM and migrations |
| Frontend | Django templates, responsive CSS, vanilla JS |
| Authentication | Django users, password hashing, session cookies, CSRF, password validation |
| Images | Pillow validation for uploaded raster images; bundled original category illustrations |
| Reports | Server-generated CSV using Python standard library |

`config/` contains settings and root URLs. `rentals/` contains models, forms, views, URL routes, booking services, templates, static assets and tests. The management command seeds ten fictional listings representing common Indian vehicle models. Their names are used illustratively and prices are invented, not researched rental quotes. No real fleet, availability or customer records are claimed. Admin can upload actual photos for each vehicle.

Data relationships: Django User (customer/staff role) 1—1 Profile; User 1—many Booking; Vehicle 1—many Booking; Booking 1—1 Payment; Booking 1—many Complaint. Admin is a Django staff user rather than a separate password table. See `docs/REQUIREMENTS.md` for detailed synopsis mapping and `docs/ARCHITECTURE.md` for design.

## 6. Booking rules and limitations

- Dates are inclusive; a same-day rental is one day. Past dates, reversed dates and periods above 90 days are rejected.
- Pending and confirmed requests reserve dates. Rejected, cancelled and completed bookings do not block dates. Admin must review pending requests; there is no automatic expiration job.
- SQLite IMMEDIATE transactions serialize writes during the availability check and reservation. SQLite triggers prevent overlapping active bookings on insert/update. Historical rate and total are saved at reservation time. Server recomputes all prices; browser estimates are informational.
- Customers access only their bookings, and staff-only pages require a staff account. The application uses CSRF-protected POSTs for changes, password hashing and Django validation. Staff have full rental-operations access; finer employee roles are not implemented.
- All payments are offline records. Real online payments, GPS, email/SMS, mobile apps, reviews, verified licence checks, agreements and pickup/return logistics remain future scope. No bank/card details are collected.
- SQLite suits a small academic deployment, not high-volume concurrent production traffic. DEBUG defaults on for local use. Do not expose Django development server or demo accounts on the public internet. Production requires HTTPS, private secret key, appropriate hosts, static/media serving, backups, rate limiting, monitoring and security review. Future migrations that rebuild the booking table must explicitly recreate the SQLite overlap triggers.

## 7. Verification

```bash
python -m unittest discover -s checks -v
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test rentals -v 2
```

Standalone rule and SQLite trigger tests: **15 passed** during packaging. Python compilation and JavaScript syntax checks also passed. Django integration tests (17 test methods) and Django system checks were **not executed in the packaging environment** because Django was missing and pip could not reach its package repository (DNS/network restriction). They are included for execution after setup; do not treat this project as fully runtime-certified before passing them. See `docs/VERIFICATION.md`.

## 8. Troubleshooting

- `ModuleNotFoundError: django`: activate the venv or use its Python explicitly, then install requirements.
- `no such table`: run `python manage.py migrate`.
- Empty fleet: register an owner, add an actual vehicle and approve the listing.
- Port 8000 occupied: run `python manage.py runserver 127.0.0.1:8001`.
- Cannot sign in as administrator: create your own administrator with `python manage.py createsuperuser`, or reset an existing administrator with `python manage.py changepassword USERNAME`.
- DB busy: retry once other writes finish; SQLite serializes writers.
- To reset a disposable demo: stop the server, back up `db.sqlite3`, delete it only if you intend to erase all local records, then migrate and seed again.

## Real inventory and map update

The map now uses OpenFreeMap vector maps with MapLibre GL JS. See https://openfreemap.org/quick_start/ and https://openfreemap.org/terms-of-service/. Internet access and WebGL are required. No API key is needed. The route form uses map pins, actual map labels when available, GPS or manual coordinates; address autocomplete is not supplied. No preset landmark coordinates are used. Road routing is optional and uses OSRM, with the existing labelled straight-line fallback.

To remove seed inventory from an existing database, stop the server and back up db.sqlite3, then run:

```bash
python manage.py purge_demo_data
python manage.py purge_demo_data --apply
```

The first command is read-only. The second deletes only matching seeded vehicles without history, archives those with closed history, and leaves modified listings or unresolved reservations for manual review. Actual user vehicles and historical bookings are preserved. Add `--disable-demo-users` to preview or apply optional deactivation of matching unused synthetic non-admin accounts. Existing administrator accounts are never disabled by this command. Create your own administrator and change any known demo credentials before deployment. Do not run `seed_demo` or `seed_ride_demo` again on a real database.
