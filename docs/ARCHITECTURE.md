# Architecture

```mermaid
flowchart LR
    C[Customer browser] --> U[Django URLs and views]
    A[Admin browser] --> U
    U --> F[Forms and authentication]
    U --> S[Booking service]
    F --> O[Django ORM]
    S --> O
    O --> DB[(SQLite3)]
    U --> T[HTML templates and static assets]
    T --> C
    T --> A
```

```mermaid
erDiagram
    USER ||--o| PROFILE : has
    USER ||--o{ BOOKING : requests
    VEHICLE ||--o{ BOOKING : reserves
    BOOKING ||--|| PAYMENT : records
    USER ||--o{ COMPLAINT : submits
    BOOKING ||--o{ COMPLAINT : concerns
```

Booking lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Confirmed
    Pending --> Rejected
    Pending --> Cancelled
    Confirmed --> Completed
    Confirmed --> Cancelled
    Rejected --> [*]
    Completed --> [*]
    Cancelled --> [*]
```

The booking service validates dates, starts a short atomic IMMEDIATE transaction, queries the active vehicle and conflicting reservations, computes the total with Decimal, inserts the booking and inserts its offline payment record. Either both writes commit or both roll back. Database triggers defend the overlap invariant even if future application code bypasses the service. SQLite does not provide unlimited write concurrency; it serializes writes. Model constraints prevent reversed dates and nonpositive booking prices. User ownership and staff permissions are enforced in views.

References for technical implementation: Django 5.2 documentation, https://docs.djangoproject.com/en/5.2/ref/databases/ and https://docs.djangoproject.com/en/5.2/ref/models/constraints/ .
