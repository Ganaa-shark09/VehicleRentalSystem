from django.db import migrations
# SQLite trigger protects the invariant even if future code bypasses the service.
def trigger_sql(operation):
    exclude = 'AND b.id <> NEW.id' if operation == 'UPDATE' else ''
    return f'''CREATE TRIGGER rental_no_overlap_{operation.lower()}
    BEFORE {operation} ON rentals_booking
    WHEN NEW.status IN ('pending','confirmed') AND EXISTS (
      SELECT 1 FROM rentals_booking b WHERE b.vehicle_id=NEW.vehicle_id
        AND b.status IN ('pending','confirmed') AND b.start_date<=NEW.end_date
        AND b.end_date>=NEW.start_date {exclude})
    BEGIN SELECT RAISE(ABORT,'Overlapping vehicle booking'); END;'''
def install_triggers(apps, schema_editor):
    # Execute each complete trigger as a single statement, not split at semicolons.
    for operation in ('INSERT','UPDATE'):
        schema_editor.execute(trigger_sql(operation))

def remove_triggers(apps, schema_editor):
    for operation in ('insert','update'):
        schema_editor.execute(f'DROP TRIGGER IF EXISTS rental_no_overlap_{operation};')

class Migration(migrations.Migration):
    dependencies=[('rentals','0001_initial')]
    operations=[migrations.RunPython(install_triggers, remove_triggers)]
