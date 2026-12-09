from io import BytesIO
from django.db import migrations, models
import django.db.models.deletion
from PIL import Image


def import_existing_photos(apps, schema_editor):
    """Copy readable legacy media into SQLite; never delete existing files."""
    Vehicle = apps.get_model('rentals', 'Vehicle')
    Photo = apps.get_model('rentals', 'VehiclePhoto')
    db = schema_editor.connection.alias
    types = {'JPEG':'image/jpeg','PNG':'image/png','WEBP':'image/webp',
             'GIF':'image/gif','AVIF':'image/avif'}
    limit = 5 * 1024 * 1024
    imported = 0
    missing = []
    for vehicle in Vehicle.objects.using(db).exclude(image='').iterator():
        try:
            with vehicle.image.open('rb') as source:
                data = source.read(limit + 1)
            if not data or len(data) > limit:
                raise ValueError('empty or too large')
            with Image.open(BytesIO(data)) as image:
                mime = types.get(image.format)
                if not mime or image.width * image.height > 25_000_000:
                    raise ValueError('unsupported image or resolution')
                image.verify()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            missing.append(vehicle.pk)
            continue
        Photo.objects.using(db).update_or_create(vehicle_id=vehicle.pk, defaults={'data':data,'content_type':mime})
        imported += 1
    if imported or missing:
        print(f'\nImported {imported} existing vehicle photograph(s) into SQLite.')
    if missing:
        print(f'Legacy images unavailable or invalid for vehicle IDs {missing}. Re-upload those photographs; all vehicle records were retained.')


class Migration(migrations.Migration):
    dependencies = [('rentals', '0003_account_roles')]
    operations = [
        migrations.CreateModel(
            name='VehiclePhoto',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('data', models.BinaryField()),
                ('content_type', models.CharField(max_length=32)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('vehicle', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='stored_photo', to='rentals.vehicle')),
            ],
        ),
        migrations.RunPython(import_existing_photos, migrations.RunPython.noop),
    ]
