from odoo import fields, models


class RestauroTipDistribution(models.Model):
    _name = "restauro.tip_distribution"
    _description = "Tip Pool Distribution Record"
    _order = "calculated_at desc"

    staff_id = fields.Many2one(
        "restauro.staff", required=True, ondelete="cascade"
    )
    shift_id = fields.Many2one("restauro.shift", ondelete="set null")
    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    gross_tips = fields.Float(digits=(10, 2), default=0)
    distributed_tips = fields.Float(digits=(10, 2), default=0)
    pool_method = fields.Selection(
        [
            ("keep_with_server", "Keep with Server"),
            ("pool_by_hours", "Pool by Hours Worked"),
            ("equal_split", "Equal Split"),
        ],
        default="keep_with_server",
        required=True,
    )
    calculated_at = fields.Datetime()
    override_by = fields.Many2one("res.users", ondelete="set null")
    override_reason = fields.Text()
