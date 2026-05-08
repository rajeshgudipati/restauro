from odoo import fields, models


class RestauroFinancialObligation(models.Model):
    _name = "restauro.financial_obligation"
    _description = "Recurring Financial Obligation (rent, insurance, etc.)"
    _order = "next_due_date"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True)
    obligation_type = fields.Selection(
        [
            ("rent", "Rent"),
            ("insurance", "Insurance"),
            ("loan", "Loan Payment"),
            ("utility", "Utility"),
            ("license", "License / Permit"),
            ("other", "Other"),
        ],
        default="rent",
        required=True,
    )
    amount = fields.Float(digits=(12, 2), default=0)
    due_day_of_month = fields.Integer(default=1)
    frequency = fields.Selection(
        [
            ("monthly", "Monthly"),
            ("quarterly", "Quarterly"),
            ("annual", "Annual"),
        ],
        default="monthly",
        required=True,
    )
    next_due_date = fields.Date()
    vendor_id = fields.Many2one("res.partner", ondelete="set null", string="Payee")
    escalation_pct = fields.Float(digits=(5, 2), default=0)
    anniversary_date = fields.Date()
    notes = fields.Text()
