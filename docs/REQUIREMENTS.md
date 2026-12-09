# Synopsis traceability

Source: `synopsis ankitajadhav.docx`, Vehicle Rental System, MCA I, Ankita Jadhav, pages 2–11. The prose is authoritative for the current/future scope; diagrams add offline payment bookkeeping, reports and support functionality. This table describes implemented source-code paths, not an assertion that all integration tests have been executed.

| Requirement | Source | Implementation |
|---|---|---|
| Registration, login, logout | pp. 3–5 | RegisterForm, Django LoginView/LogoutView, Profile |
| Home page | p. 4 | home view and template |
| Listing cars, bikes, scooters with image, rate and details | pp. 2–5 | Vehicle model, home/fleet/detail, uploads and original fallback illustrations |
| Search type, price, availability | pp. 4–5 | SearchForm, fleet query, available_vehicles |
| Select dates and request booking | pp. 4–5 | DatesForm, book view, create_booking |
| Availability and booking management | pp. 4–5 | inclusive overlap rule, SQLite triggers, my bookings and staff workflow |
| Add, edit, delete vehicle and update rates | pp. 3–7, use case p. 9 | VehicleForm, staff CRUD; archive if history exists |
| View/manage customer records | pp. 5–7 | customer listing, profiles, built-in admin user records |
| Store vehicle, customer and booking data | pp. 3–6, 10 | SQLite3, Django ORM migrations |
| Payment entity and make-payment use case | pp. 8–9 | offline payment record and status; real payment integration explicitly future scope pp. 7, 10 |
| Reports and complaints | use case p. 9 | CSV reports, complaint records and staff responses |
| Security and maintainability | p. 6 | auth, permissions, CSRF, validation, split service/form/view code, tests |
| Usability, compatibility, efficiency | p. 6 | responsive layouts, searchable catalogue, clear errors and navigation; cross-browser testing pending |
| Future features | pp. 7, 10–11 | live payments, GPS, reviews, verified licence, agreements, email/SMS, mobile app and pickup/return tracking deferred |

## Explicit design decisions

- Brand name Roadwise; INR, Indian timezone, illustrative Indian-market models.
- One listing = one physical vehicle; registration identifier is unique.
- Both endpoints of date range charged; max 90 days; pending bookings reserve the range until reviewed.
- Users and administrators share Django authentication and role flags (no plaintext password tables).
- Offline payment is recorded to reconcile the ER/use-case diagram with the text's online-payment future scope.
- Advanced filtering and booking history are implemented because they also appear in current functional requirements despite being repeated in the future scope.
- Vehicle data with historic bookings is archived rather than hard-deleted to preserve referential integrity.
