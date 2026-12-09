from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import password_validation
from django.db import transaction, IntegrityError
from uuid import uuid4
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import RegexValidator
from .models import Vehicle, VehiclePhoto, Profile, Complaint
from .photos import read_photo
from .rules import rental_days

class EmailLoginForm(AuthenticationForm):
    username = forms.CharField(label='Email or existing username', max_length=254, widget=forms.TextInput(attrs={'autocomplete':'username','autofocus':True}))
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['username'].max_length = 254
        self.fields['username'].widget.attrs['maxlength'] = 254

class RegisterForm(forms.Form):
    role = forms.ChoiceField(label='Account type', choices=Profile.Role.choices, initial=Profile.Role.CUSTOMER, required=False, help_text='Customers rent vehicles. Vehicle owners list their own vehicles.')
    email = forms.EmailField(max_length=254)
    first_name = forms.CharField(max_length=150, label='First name', required=False)
    last_name = forms.CharField(max_length=150, required=False)
    phone = forms.CharField(max_length=20, required=False, validators=[RegexValidator(r'^\+?[0-9 ()-]{7,20}$','Enter a valid phone number.')])
    password1 = forms.CharField(label='Password', strip=False, widget=forms.PasswordInput(attrs={'autocomplete':'new-password'}), help_text=password_validation.password_validators_help_text_html())
    password2 = forms.CharField(label='Confirm password', strip=False, widget=forms.PasswordInput(attrs={'autocomplete':'new-password'}))
    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError('An account already uses this email.')
        return email
    def clean(self):
        data = super().clean()
        password = data.get('password1')
        if password and data.get('password2') and password != data['password2']:
            self.add_error('password2', 'Passwords do not match.')
        if password:
            candidate = User(email=data.get('email',''), first_name=data.get('first_name',''), last_name=data.get('last_name',''))
            try: password_validation.validate_password(password, candidate)
            except forms.ValidationError as exc: self.add_error('password1', exc)
        return data
    def save(self):
        data = self.cleaned_data
        with transaction.atomic():
            if User.objects.filter(email__iexact=data['email']).exists() or User.objects.filter(username__iexact=data['email']).exists():
                raise IntegrityError('Email already registered')
            user = User.objects.create_user(username='rw_'+uuid4().hex, email=data['email'], password=data['password1'], first_name=data['first_name'], last_name=data['last_name'])
            Profile.objects.create(user=user, phone=data['phone'], role=data['role'] or Profile.Role.CUSTOMER)
        return user

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['phone','address','licence_number']
        widgets = {'address':forms.Textarea(attrs={'rows':3})}

class DatesForm(forms.Form):
    start_date = forms.DateField(label='Pickup date',widget=forms.DateInput(attrs={'type':'date'}))
    end_date = forms.DateField(label='Return date',widget=forms.DateInput(attrs={'type':'date'}))
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for name in ('start_date','end_date'): self.fields[name].widget.attrs['min'] = timezone.localdate().isoformat()
    def clean(self):
        data = super().clean()
        start,end = data.get('start_date'),data.get('end_date')
        if start and end:
            try: rental_days(start,end,timezone.localdate())
            except ValueError as exc: raise forms.ValidationError(str(exc))
        return data

class SearchForm(DatesForm):
    q = forms.CharField(required=False,label='Search',max_length=100,widget=forms.TextInput(attrs={'placeholder':'Brand or vehicle name'}))
    kind = forms.ChoiceField(required=False,choices=[('','All types')]+list(Vehicle.Kind.choices),label='Vehicle type')
    max_price = forms.DecimalField(required=False,min_value=0,max_digits=10,decimal_places=2,label='Max ₹ / day')
    sort = forms.ChoiceField(required=False,choices=[('','Recommended'),('low','Price: low to high'),('high','Price: high to low')])
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['start_date'].required = self.fields['end_date'].required = False
        self.order_fields(['q','kind','max_price','start_date','end_date','sort'])
    def clean(self):
        data=super().clean()
        if bool(data.get('start_date')) != bool(data.get('end_date')): raise forms.ValidationError('Choose both pickup and return dates to check availability.')
        return data

class VehicleForm(forms.ModelForm):
    photo = forms.ImageField(
        label='Vehicle photograph', required=False,
        widget=forms.FileInput(attrs={'accept':'image/jpeg,image/png,image/webp,image/gif,image/avif'}),
        help_text='JPEG, PNG, WebP, GIF or AVIF, up to 5 MB. Leave empty when editing to keep the current photograph.',
    )

    class Meta:
        model=Vehicle
        fields=['name','kind','brand','model','registration','fuel','seats','transmission','daily_rate','description','photo','is_active']
        widgets={'description':forms.Textarea(attrs={'rows':4})}
        labels={'is_active':'Publish vehicle (available for rental)'}

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        self.photo_payload = None
        if photo:
            try:
                self.photo_payload = read_photo(photo)
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
        return photo

    def save_photo(self, vehicle):
        payload = getattr(self, 'photo_payload', None)
        if payload is not None:
            data, mime = payload
            VehiclePhoto.objects.update_or_create(vehicle=vehicle, defaults={'data':data, 'content_type':mime})

    def save(self, commit=True):
        if not commit:
            # The caller must persist the vehicle before save_photo().
            return super().save(commit=False)
        with transaction.atomic():
            vehicle = super().save(commit=True)
            self.save_photo(vehicle)
        return vehicle

class ComplaintForm(forms.ModelForm):
    class Meta:
        model=Complaint
        fields=['subject','message']
        widgets={'message':forms.Textarea(attrs={'rows':4})}
class ComplaintResponseForm(forms.ModelForm):
    class Meta:
        model=Complaint
        fields=['response','resolved']
        widgets={'response':forms.Textarea(attrs={'rows':4})}

class OwnerVehicleForm(VehicleForm):
    class Meta(VehicleForm.Meta):
        fields = [name for name in VehicleForm.Meta.fields if name != 'is_active']
