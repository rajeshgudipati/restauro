from odoo import fields, models


class RestauroTaxRemittance(models.Model):
    _name = "restauro.tax_remittance"
    _description = "Monthly Sales Tax Remittance Record"
    _order = "period_end desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    jurisdiction = fields.Char(required=True)
    period_start = fields.Date()
    period_end = fields.Date()
    collected_amount = fields.Float(digits=(14, 2), default=0)
    rate_source = fields.Selection(
        [
            ("avalara", "Avalara"),
            ("taxjar", "TaxJar"),
            ("mock", "Mock (dev)"),
        ],
        default="mock",
    )
    report_url = fields.Char()
    filed_at = fields.Datetime()
    status = fields.Selection(
        [("pending", "Pending"), ("filed", "Filed")],
        default="pending",
        required=True,
    )
