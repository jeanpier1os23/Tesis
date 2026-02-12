from django import template

register = template.Library()

@register.filter
def mul(value, arg):
    """Multiplica value por arg"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        try:
            return value * arg
        except:
            return value

@register.filter
def percentage(value):
    """Convierte decimal a porcentaje (0.5 → 50)"""
    try:
        return float(value) * 100
    except (ValueError, TypeError):
        return value