# Verification record

Packaging environment: Python 3.13, standard-library SQLite, Node.js syntax checker. Django dependency download was blocked by network/DNS failure. No live Django server was started and no rendered browser screenshots are represented as actual output.

Executed successfully:
- `python -m unittest discover -s checks -v`: 15/15 passed. Covers inclusive dates, invalid ranges, maximum period, Decimal price, overlap logic, transition map and actual SQLite insert/update triggers.
- `python -m compileall -q config rentals manage.py`: passed.
- `node --check rentals/static/rentals/app.js`: passed.

After installing requirements, run `python manage.py migrate`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and `python manage.py test rentals -v 2`. The 17 Django test methods cover registration, page rendering, booking creation and pricing, overlap prevention, cancellation/rejection, DB trigger enforcement, staff/customer isolation, CSRF, payment/refund, archival and search. Their results are pending.

Manual checks recommended after the Django tests: complete the walkthrough in README; test desktop/mobile in Chrome/Firefox/Edge; upload a valid JPG/PNG and attempt invalid/oversized input; review errors; verify CSV export; test separate customer and staff sessions. This project is intended for local college demonstration; production readiness has not been established.
