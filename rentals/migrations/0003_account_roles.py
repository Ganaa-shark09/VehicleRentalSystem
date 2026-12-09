from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

def check_emails(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT LOWER(email) FROM auth_user WHERE email <> '' GROUP BY LOWER(email) HAVING COUNT(*) > 1 LIMIT 1")
        if cursor.fetchone():
            raise RuntimeError('Duplicate emails exist in the database. Assign distinct emails to the affected existing accounts before retrying migration 0003. No accounts will be deleted.')

class Migration(migrations.Migration):
    dependencies = [('rentals', '0002_booking_overlap'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.RunPython(check_emails, migrations.RunPython.noop),
        migrations.AddField(model_name='profile', name='role', field=models.CharField(choices=[('customer', 'Customer'), ('owner', 'Vehicle owner')], default='customer', max_length=12)),
        migrations.AddField(model_name='vehicle', name='owner', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='owned_vehicles', to=settings.AUTH_USER_MODEL)),
        migrations.RunSQL("CREATE UNIQUE INDEX roadwise_unique_email ON auth_user (LOWER(email)) WHERE email <> ''", "DROP INDEX roadwise_unique_email"),
    ]
