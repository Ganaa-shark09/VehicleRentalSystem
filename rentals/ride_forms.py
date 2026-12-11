from django import forms
from .ride_rules import validate_trip

class LocationField(forms.DecimalField):
    def __init__(self,latitude=True,**kwargs):
        bound=90 if latitude else 180
        super().__init__(max_digits=9,decimal_places=6,min_value=-bound,max_value=bound,widget=forms.NumberInput(attrs={'step':'0.000001','inputmode':'decimal'}),**kwargs)

class RideQuoteForm(forms.Form):
    pickup = forms.CharField(max_length=180,widget=forms.TextInput(attrs={'placeholder':'Pickup name or map location','autocomplete':'off'}))
    destination = forms.CharField(max_length=180,widget=forms.TextInput(attrs={'placeholder':'Drop-off name or map location','autocomplete':'off'}))
    pickup_lat = LocationField(label='Pickup latitude')
    pickup_lng = LocationField(latitude=False,label='Pickup longitude')
    destination_lat = LocationField(label='Destination latitude')
    destination_lng = LocationField(latitude=False,label='Destination longitude')
    online_route = forms.BooleanField(required=False,initial=False,label='Use online road routing (shares only pickup and destination coordinates with OSRM)')
    def clean(self):
        d=super().clean()
        if all(k in d for k in ('pickup_lat','pickup_lng','destination_lat','destination_lng')):
            try: validate_trip((d['pickup_lat'],d['pickup_lng']),(d['destination_lat'],d['destination_lng']))
            except ValueError as exc: raise forms.ValidationError(str(exc))
        return d

class RideFleetForm(forms.Form):
    latitude=LocationField(label='Latitude')
    longitude=LocationField(latitude=False,label='Longitude')
    online=forms.BooleanField(required=False,initial=True,label='Available to receive new ride requests')
