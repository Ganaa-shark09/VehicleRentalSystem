# Roadwise ride-hailing extension

This is an incremental academic MVP, inspired by the pickup/drop, fare choice and trip lifecycle of ride-hailing apps. It does not integrate with Uber or Ola. Existing accounts, daily rentals, photographs stored in SQLite, payment records and bookings are retained. An owner-driver uses their already-approved vehicle; a dedicated ride-only enrollment prevents rental and ride conflicts.

## Installation (Windows Git Bash)

Stop the server. Save `VehicleRentalSystem_Ride_Hailing.patch` beside `manage.py` in the existing project with the SQLite-photo update installed. Run:

```bash
cd /d/PROJECTS/VehicleRentalSystem/VehicleRentalSystem
source .venv-windows/Scripts/activate
PATCH=./VehicleRentalSystem_Ride_Hailing.patch
ls -l "$PATCH" && cp db.sqlite3 "db.sqlite3.backup-$(date +%Y%m%d-%H%M%S)" && git apply --check "$PATCH" && git apply "$PATCH"
python manage.py check && python manage.py migrate && python manage.py makemigrations --check --dry-run && python manage.py test rentals -v 2
```

Stop if a command fails. No new pip requirements. The new migration is `rentals.0005_ride_hailing`. The original application must already include the role and SQLite photo fixes. If a patch check fails, don't force it; keep the error output. The backup is a database-only backup, made with the server stopped. Do not reverse the migration after creating trips unless you intend to lose those trip records.

Optional demo inventory (three fictional approved owner-drivers in Pune, separate from daily rental inventory):

```bash
python manage.py seed_ride_demo
python manage.py runserver
```

Running the seed command again refreshes eligible demo drivers' last location; active trips, existing passwords and real accounts are preserved. Only for DEBUG/local demos. Newly created demo drivers all use `RoadwiseRide!26` and these usernames/emails: `ride_demo_car@example.invalid`, `ride_demo_bike@example.invalid`, `ride_demo_scooter@example.invalid`. Existing demo customer remains `demo_customer` / `RoadwiseCustomer!26`, administrator `demo_admin` / `RoadwiseAdmin!26` unless changed. Use separate browser profiles/incognito for two simultaneous accounts.

## Walkthrough

1. Customer logs in, opens `/rides/`. Select Pune city centre and Pune railway station from local approximate landmark suggestions, or click pins on the map. Optionally permit OSRM online road routing. Compare rides, select Car, and request it. Quote lasts 10 minutes. Fare and account are verified on the server.
2. Open `/rides/driver/` as `ride_demo_car@example.invalid` in a different browser profile. New requests appear via polling (10 seconds while visible). Open the assigned ride; accept, mark arrived, start, and complete. You may update the driver's shared position using the map or browser geolocation. Payment is cash/offline and the fare is an estimate, not a processed payment.
3. Passenger follows `/rides/history/` and trip status. Polling updates status and the last explicitly shared position after acceptance. No background GPS. The administrator sees all rides and may cancel active requests at `/rides/manage/`.
4. To use real owner accounts, register/upload a vehicle as before and approve it via admin. In the driver workspace, enroll the approved vehicle for rides, set location and go online. Unresolved pending/confirmed daily bookings must first be resolved by the administrator. While enrolled, it is excluded from daily rentals, even if offline. Return to daily rentals after any active ride has ended. Re-share your location after 2 hours to remain eligible.
5. Without demo drivers, if none within 25 km of pickup, the quote still appears but requesting is disabled. An assigned driver may decline; the passenger can request again. Requests do not auto-expire in the background; the customer, driver (within allowed states) or administrator can resolve them.

## Pricing / matching

Rates are illustrative, not real Uber/Ola rates. Car ₹50 + ₹14/km + ₹1.50/min; bike ₹25 + ₹8/km + ₹0.75/min; scooter ₹25 + ₹7/km + ₹0.65/min. Server rounds to 2 decimal places. Trip range 100 m to 250 km. Nearest eligible owner-driver is matched using straight-line pickup distance. A single driver, passenger and vehicle cannot have two active rides. Existing approved vehicles become ride-eligible only after enrollment. SQLite IMMEDIATE transactions, partial unique constraints and cross-table triggers protect assignment and prevent daily-rental conflicts.

## External services and limitations

- Leaflet 1.9.4 (https://leafletjs.com/examples/quick-start/) from pinned CDN with integrity hashes, OpenStreetMap raster tiles with attribution (https://operations.osmfoundation.org/policies/tiles/). Internet is needed for the map; no tile prefetch/bulk download. Coordinate inputs and local landmarks are available without the map. City/landmark coordinates are approximate presets, not a live address database. No public Nominatim autocomplete or public geocoding integration. Type a label and choose its location manually if not a preset.
- OSRM (https://project-osrm.org/docs/) public demo `https://router.project-osrm.org` can provide road distance, duration, geometry using the car routing profile for all categories. The route is sent only when the user explicitly opts in; only coordinates, not names or addresses, are sent. Successful responses cached for 10 minutes; requests throttled to <=1/sec in a single-process demo. Timeout/failure/no route results use labelled approximate straight-line distances and assumed 25 km/h speed. These estimates do not represent traffic or real driver ETAs. External services are best-effort, not guaranteed. Replace public map/routing infrastructure before real-world or high-volume deployment. Configure private routing server with `export ROADWISE_OSRM_URL=https://your-osrm-host` or disable external routing with `export ROADWISE_OSRM_URL=''` before starting Django. See https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server and https://routing.openstreetmap.de/about.html.
- Browser geolocation needs permission and a secure context (localhost generally qualifies). Mobile access via plain LAN HTTP may not support it. Location sharing is a user action; no continuous tracking, phone OTP, mobile apps, online payments, automated dispatch retries, legal/licence verification, emergency services or commercial safety controls. Trip history is private to the assigned customer, driver and admin. The owner acts as driver; no separate employee driver accounts.

## Verification

Executed in build environment: `python -m unittest discover -s checks -v` (28 tests: 15 existing + 13 new, including exact SQLite trigger SQL), Python syntax and Node.js syntax checks, patch applicability. Django dependency installation was unavailable; 14 new Django test cases are included in `rentals/test_rides.py` and full runtime integration, migration and browser/API tests must be run on the user's machine. No live route request was made here. To validate routes without third-party access, use coordinate inputs and leave online routing unchecked.
