"""Pure Python rules: deliberately independent of Django for fast unit checks."""
from decimal import Decimal
MAX_RENTAL_DAYS = 90
BLOCKING_STATUSES = ('pending','confirmed')
TRANSITIONS = {'pending': {'confirmed','rejected','cancelled'}, 'confirmed': {'completed','cancelled'}, 'rejected': set(), 'cancelled': set(), 'completed': set()}

def rental_days(start, end, today):
    if start < today: raise ValueError('Pickup date cannot be in the past.')
    if end < start: raise ValueError('Return date must be on or after pickup.')
    days = (end-start).days+1
    if days > MAX_RENTAL_DAYS: raise ValueError('Maximum rental period is 90 days.')
    return days

def rental_total(rate, days):
    return (Decimal(str(rate))*days).quantize(Decimal('0.01'))

def overlaps(a_start,a_end,b_start,b_end):
    return a_start <= b_end and b_start <= a_end
