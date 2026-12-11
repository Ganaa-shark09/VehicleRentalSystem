from django.contrib import admin
from .models import Profile, Vehicle, Booking, Payment, Complaint
from .forms import VehicleForm
admin.site.site_header='Roadwise administration'
admin.site.site_title='Roadwise admin'
admin.site.index_title='System records'
@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    form = VehicleForm
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        form.save_photo(obj)
    list_display=('name','kind','registration','owner','daily_rate','is_active')
    readonly_fields=('owner',)
    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request,obj) and not (obj and obj.rides.filter(status__in=('requested','accepted','arrived','in_progress')).exists())
    list_filter=('kind','is_active')
    search_fields=('name','registration','brand')
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display=('user','phone','role')
    search_fields=('user__username','phone')
class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
    def has_delete_permission(self,request,obj=None): return False
@admin.register(Booking)
class BookingAdmin(ReadOnlyAdmin):
    list_display=('reference','customer','vehicle','start_date','end_date','status','total_amount')
    list_filter=('status','start_date')
    search_fields=('customer__username','vehicle__name')
@admin.register(Payment)
class PaymentAdmin(ReadOnlyAdmin):
    list_display=('booking','amount','status','recorded_at')
@admin.register(Complaint)
class ComplaintAdmin(ReadOnlyAdmin):
    list_display=('subject','customer','booking','resolved','created_at')
