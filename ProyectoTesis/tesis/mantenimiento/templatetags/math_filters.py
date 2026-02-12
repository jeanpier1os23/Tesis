# mantenimiento/templatetags/math_filters.py
from django import template

register = template.Library()

@register.filter
def mul(value, arg):
    """Multiplica el valor por el argumento"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return value

@register.filter
def div(value, arg):
    """Divide el valor por el argumento"""
    try:
        return float(value) / float(arg)
    except (ValueError, TypeError, ZeroDivisionError):
        return value

@register.filter
def add(value, arg):
    """Suma el valor con el argumento"""
    try:
        return float(value) + float(arg)
    except (ValueError, TypeError):
        return value