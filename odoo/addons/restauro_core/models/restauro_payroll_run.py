from odoo import fields, models


class RestauroPayrollRun(models.Model):
    _name = "restauro.payroll_run"
    _description = "Gusto Payroll Run"
    _order = "period_end desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    period_start = fields.Date(required=True)
    period_end = fields.Date(required=True)
    gusto_run_id = fields.Char()
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted to Gusto"),
            ("mock_submitted", "Mock Submitted (dev)"),
            ("processing", "Processing"),
            ("completed", "Completed"),
            ("failed", "Failed"),
        ],
        default="draft",
        required=True,
    )
    total_gross = fields.Float(digits=(12, 2), default=0)
    total_tips = fields.Float(digits=(12, 2), default=0)
    submitted_at = fields.Datetime()
