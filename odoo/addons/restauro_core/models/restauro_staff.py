from odoo import fields, models


class RestauroStaff(models.Model):
    _name = "restauro.staff"
    _description = "Restaurant Staff Member"
    _order = "name"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True)
    role = fields.Selection(
        [
            ("server", "Server"),
            ("bartender", "Bartender"),
            ("host", "Host"),
            ("busser", "Busser"),
            ("cook", "Cook"),
            ("manager", "Manager"),
            ("owner", "Owner"),
        ],
        default="server",
        required=True,
    )
    hourly_rate = fields.Float(digits=(8, 2), default=0)
    pin = fields.Char(size=10)
    odoo_user_id = fields.Many2one(
        "res.users", ondelete="set null", string="Odoo User"
    )
    timesheet_ids = fields.One2many(
        "restauro.timesheet_entry", "staff_id", "Timesheet Entries"
    )
    tip_distribution_ids = fields.One2many(
        "restauro.tip_distribution", "staff_id", "Tip Distributions"
    )
