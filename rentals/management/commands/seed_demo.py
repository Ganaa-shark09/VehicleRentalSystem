from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.conf import settings
from django.db import transaction
from rentals.models import Vehicle, Profile

DATA=[('Maruti Suzuki Swift','car','Maruti Suzuki','Swift',1450,5,'Petrol','Manual','Compact hatchback for city trips and weekend getaways.'),('Hyundai i20','car','Hyundai','i20',1800,5,'Petrol','Manual','Comfortable hatchback with room for luggage.'),('Tata Nexon','car','Tata','Nexon',2400,5,'Petrol','Automatic','Spacious compact SUV for longer journeys.'),('Toyota Innova Crysta','car','Toyota','Innova Crysta',3600,7,'Diesel','Manual','Seven-seat family and group travel option.'),('Royal Enfield Classic 350','bike','Royal Enfield','Classic 350',900,2,'Petrol','Manual','Classic motorcycle for a relaxed road trip.'),('Bajaj Pulsar 150','bike','Bajaj','Pulsar 150',550,2,'Petrol','Manual','Everyday commuter motorcycle.'),('Yamaha FZ','bike','Yamaha','FZ',700,2,'Petrol','Manual','Agile motorcycle for urban rides.'),('Honda Activa 6G','scooter','Honda','Activa 6G',400,2,'Petrol','Automatic','Easy-to-ride automatic scooter for local travel.'),('TVS Jupiter','scooter','TVS','Jupiter',420,2,'Petrol','Automatic','Practical scooter for daily travel.'),('Suzuki Access 125','scooter','Suzuki','Access 125',450,2,'Petrol','Automatic','Comfortable scooter with automatic transmission.')]
class Command(BaseCommand):
    help='Add fictional fleet inventory; optionally create local demonstration accounts.'
    def add_arguments(self,parser): parser.add_argument('--accounts',action='store_true')
    @transaction.atomic
    def handle(self,*args,**options):
        for i,(name,kind,brand,model,rate,seats,fuel,trans,desc) in enumerate(DATA,1):
            Vehicle.objects.get_or_create(registration=f'DEMO-{i:03d}',defaults=dict(name=name,kind=kind,brand=brand,model=model,daily_rate=rate,seats=seats,fuel=fuel,transmission=trans,description=desc))
        self.stdout.write(self.style.SUCCESS('Demo fleet ready (fictional rates and stock).'))
        if options['accounts']:
            if not settings.DEBUG:
                self.stdout.write(self.style.WARNING('Demo accounts skipped outside DEBUG mode.')); return
            for username,password,staff in [('demo_admin','RoadwiseAdmin!26',True),('demo_customer','RoadwiseCustomer!26',False)]:
                if not User.objects.filter(username=username).exists():
                    if staff: User.objects.create_superuser(username=username,email='admin@example.invalid',password=password)
                    else:
                        user=User.objects.create_user(username=username,password=password,first_name='Demo',email='customer@example.invalid'); Profile.objects.create(user=user,phone='0000000000')
                    self.stdout.write(f'Created {username}')
                else: self.stdout.write(f'{username} already exists; password unchanged.')
