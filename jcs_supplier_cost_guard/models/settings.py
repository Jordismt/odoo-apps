from odoo import fields, models

from .cost import BUYER


class Company(models.Model):
    _inherit = 'res.company'

    jcs_target_margin = fields.Float('Target margin (%)', default=30, groups=BUYER, required=True)
    _target_margin_range = models.Constraint(
        'CHECK(jcs_target_margin >= 0 AND jcs_target_margin < 100)',
        'The target margin must be at least zero and below 100%.',
    )


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jcs_target_margin = fields.Float(related='company_id.jcs_target_margin', readonly=False, groups=BUYER)
