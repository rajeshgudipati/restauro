from odoo import fields, models


class RestauroJournalEntryBatch(models.Model):
    _name = "restauro.journal_entry_batch"
    _description = "Nightly Revenue Journal Entry Batch"
    _order = "period_end desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    period_start = fields.Date(required=True)
    period_end = fields.Date(required=True)
    total_revenue = fields.Float(digits=(14, 2), default=0)
    total_cogs = fields.Float(digits=(14, 2), default=0)
    total_labor = fields.Float(digits=(14, 2), default=0)
    total_overhead = fields.Float(digits=(14, 2), default=0)
    net_income = fields.Float(digits=(14, 2), default=0)
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("posted", "Posted"),
            ("error", "Error"),
        ],
        default="draft",
        required=True,
    )
    odoo_journal_entry_id = fields.Many2one(
        "account.move", ondelete="set null", string="Journal Entry"
    )
