# Roadwise — customer and vehicle owner update

Apply this update to the original VehicleRentalSystem folder (the folder containing manage.py).
It contains changed source files only. It does not contain or replace your database, uploaded media,
Python installation, virtual environment, or dependencies.

## Upgrade your existing Windows Git Bash installation

1. Stop Django with Ctrl+C. Make a backup of the project and `db.sqlite3` before extracting the update.
2. Extract the update ZIP into the existing project folder, allowing replacement of matching files.
   The ZIP contains `config/` and `rentals/` directly, not another nested project folder.
3. Run:

```bash
cd /d/PROJECTS/VehicleRentalSystem/VehicleRentalSystem
source .venv-windows/Scripts/activate
python manage.py check && python manage.py migrate && python manage.py test rentals -v 2 && python manage.py runserver
```

Migration 0003 adds the account role, a nullable vehicle owner foreign key, and a case-insensitive
SQLite email uniqueness index for non-empty emails. Old accounts remain customers unless staff;
old vehicles remain platform fleet. If legacy non-empty emails are duplicated, migration stops and
requires assigning unique emails to the old accounts before retrying. Do not delete the database.
Existing login sessions may need a fresh sign-in because the authentication backend changed.

## Accounts and access

- /register/ — select Customer or Vehicle owner; email, password and confirmation are required.
  Names and phone are optional. Registration uses Django password validation and hashing.
- /accounts/login/ — email and password; existing usernames also still work. Account type is
  retrieved from the database, never trusted from login input. Login routes to the appropriate workspace.
- /owner/ — owner workspace; create or edit only your own vehicles and see their booking requests.
- /manage/customers/ — administrator account list and Add account button.
- /manage/accounts/add/ — staff can create either account type without leaving their own login.
- /manage/vehicles/ — owner listings show their owner and publication state. To approve a listing,
  edit it, enable “Publish vehicle (available for rental)” and save.
- Customers may rent and view their own bookings. Owners cannot book or access customer/admin actions.
  Booking confirmation, offline payments and publishing remain administrator responsibilities.
- New or edited owner listings are unpublished until reviewed. Existing booking records remain intact.

Demo accounts are unchanged: demo_admin / RoadwiseAdmin!26 and demo_customer / RoadwiseCustomer!26.
They can also sign in as admin@example.invalid and customer@example.invalid respectively if the
original seed email was not changed. Create an owner account through the registration page.

This is a local academic demo: email ownership verification, password reset emails, identity/document
verification, owner payouts and online payments are not included. Do not expose demo accounts publicly.

## Testing

Python syntax and original 15 standalone tests pass. The update includes 11 new Django tests,
for 28 total (including the original 17, with registration updated for email). Run them locally
before demo. Full Django execution could not be performed in the build environment because Django
is unavailable and the package download was blocked. The updated runtime is not yet verified.
