from odoo import fields, models


class RestauroShift(models.Model):
    _name = "restauro.shift"
    _description = "Server Shift"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    server_id = fields.Many2one("res.users", ondelete="set null")
    opened_at = fields.Datetime(default=fields.Datetime.now)
    closed_at = fields.Datetime()
    opening_cash = fields.Float(digits=(12, 2), default=0.0)
    closing_cash = fields.Float(digits=(12, 2))
    expected_cash = fields.Float(digits=(12, 2), default=0.0)
    variance = fields.Float(digits=(12, 2), default=0.0)
    status = fields.Selection(
        [("open", "Open"), ("closed", "Closed")], default="open", required=True
    )
    order_ids = fields.One2many("restauro.order", "shift_id", "Orders")
