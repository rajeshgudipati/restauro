from odoo import fields, models


class RestauroCOGSVarianceSnapshot(models.Model):
    _name = "restauro.cogs_variance_snapshot"
    _description = "Daily COGS Variance Snapshot"
    _order = "snapshot_date desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    snapshot_date = fields.Date(required=True)
    theoretical_cogs = fields.Float(digits=(14, 2), default=0)
    actual_cogs = fields.Float(digits=(14, 2), default=0)
    variance_pct = fields.Float(digits=(8, 4), default=0)
    status = fields.Selection(
        [
            ("ok", "OK"),
            ("warning", "Warning (>5%)"),
            ("alert", "Alert (>10%)"),
        ],
        default="ok",
        required=True,
    )
    notes = fields.Text()
