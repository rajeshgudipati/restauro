from odoo import fields, models


class RestauroPaymentSchedule(models.Model):
    _name = "restauro.payment_schedule"
    _description = "ACH Vendor Payment Schedule"
    _order = "scheduled_date"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    bill_id = fields.Many2one(
        "account.move", ondelete="set null", string="Vendor Bill"
    )
    vendor_id = fields.Many2one(
        "res.partner", ondelete="set null", string="Vendor"
    )
    amount = fields.Float(digits=(12, 2), required=True, default=0)
    method = fields.Selection(
        [("ach", "ACH"), ("check", "Check"), ("card", "Card")],
        default="ach",
        required=True,
    )
    scheduled_date = fields.Date()
    executed_at = fields.Datetime()
    status = fields.Selection(
        [
            ("scheduled", "Scheduled"),
            ("mock_scheduled", "Mock Scheduled (dev)"),
            ("initiated", "Initiated"),
            ("settled", "Settled"),
            ("failed", "Failed"),
            ("cancelled", "Cancelled"),
            ("reconciliation_needed", "Reconciliation Needed"),
        ],
        default="scheduled",
        required=True,
    )
    plaid_transaction_id = fields.Char()
    modern_treasury_payment_id = fields.Char()
    remittance_sent = fields.Boolean(default=False)
    # Enum-style field; switching provider is a config change, not code change
    payment_provider = fields.Selection(
        [
            ("modern_treasury", "Modern Treasury"),
            ("stripe_ach", "Stripe ACH"),
            ("mock", "Mock (dev)"),
        ],
        default="mock",
    )
