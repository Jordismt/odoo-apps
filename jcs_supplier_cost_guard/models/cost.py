"""Shared comparison rules. All purchase prices are net of line taxes."""
from math import isclose

from odoo import fields

STATUS = [
    ('not_applicable', 'Not applicable'), ('no_history', 'No history'),
    ('quantity', 'Different quantity or unit'), ('ambiguous', 'Multiple reference lines'),
    ('rate', 'Missing exchange rate'), ('limit', 'Search limit reached'),
    ('invalid', 'Invalid price or quantity'), ('zero', 'Zero baseline · % undefined'),
    ('stable', 'Stable'), ('increase', 'Price increase'), ('decrease', 'Price decrease'),
]
BUYER = 'purchase.group_purchase_user'
MANAGER = 'purchase.group_purchase_manager'
# Only the ORM calls nested inside our own purchase.order create/write carry this object.
NESTED = object()


def root(unit):
    while unit.relative_uom_id:
        unit = unit.relative_uom_id
    return unit


def equivalent(quantity, unit, other_qty, other_unit):
    return (unit and other_unit and quantity > 0 and other_qty > 0
            and unit.factor > 0 and other_unit.factor > 0 and root(unit) == root(other_unit)
            and isclose(unit._compute_quantity(quantity, other_unit, round=False),
                        other_qty, rel_tol=1e-10, abs_tol=1e-10))


def fx(source, target, company, date, cache):
    """Refuse the default 1:1 and future-rate fallback of res.currency."""
    if source == target:
        return 1.0
    day = fields.Date.to_date(date)
    key = (source.id, target.id, company.id, day)
    if key not in cache:
        foreign = (source | target) - company.currency_id
        valid = source.env['res.currency.rate']._read_group([
            ('currency_id', 'in', foreign.ids), ('name', '<=', day),
            ('company_id', 'in', [False, company.root_id.id]),
        ], ['currency_id'])
        cache[key] = (source._convert(1, target, company, day, round=False)
                      if len(valid) == len(foreign) else None)
    return cache[key]
