from django.urls import path
from . import ride_views as v
urlpatterns=[
    path('',v.ride_home,name='ride_home'),
    path('request/',v.ride_request,name='ride_request'),
    path('history/',v.ride_history,name='ride_history'),
    path('driver/',v.driver_dashboard,name='driver_dashboard'),
    path('driver/poll/',v.driver_poll,name='driver_poll'),
    path('driver/vehicle/<int:pk>/',v.driver_location_form,name='driver_location'),
    path('driver/vehicle/<int:pk>/unenroll/',v.driver_unenroll,name='driver_unenroll'),
    path('manage/',v.ride_manage,name='ride_manage'),
    path('<int:pk>/',v.ride_detail,name='ride_detail'),
    path('<int:pk>/status/',v.ride_status,name='ride_status'),
    path('<int:pk>/action/',v.ride_action,name='ride_action'),
]
