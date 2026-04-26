import pytz

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RestauroRestaurant(models.Model):
    _name = "restauro.restaurant"
    _description = "Restaurant Location"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    _sql_constraints = [
        ("slug_unique", "UNIQUE(restaurant_slug)", "Restaurant slug must be unique."),
    ]

    name = fields.Char(string="Name", required=True, tracking=True)
    restaurant_slug = fields.Char(
        string="Slug",
        required=True,
        help="URL-safe identifier used for the public QR menu endpoint.",
    )
    address = fields.Text(string="Address")
    timezone = fields.Selection(
        selection="_tz_get",
        string="Timezone",
        default="America/New_York",
        required=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.ref("base.USD"),
    )
    avg_covers_per_day = fields.Integer(
        string="Avg Covers / Day (Weekday)",
        tracking=True,
    )
    avg_covers_weekend = fields.Integer(
        string="Avg Covers / Day (Weekend)",
        tracking=True,
    )
    seating_capacity = fields.Integer(string="Seating Capacity")
    active = fields.Boolean(default=True)

    supply_ratio_ids = fields.One2many(
        "restauro.supply_ratio", "restaurant_id", string="Supply Ratios"
    )

    @api.model
    def _tz_get(self):
        return [
            (tz, tz)
            for tz in sorted(
                pytz.all_timezones,
                key=lambda t: t if not t.startswith("Etc/") else "_",
            )
        ]

    @api.constrains("restaurant_slug")
    def _check_slug(self):
        for rec in self:
            if not rec.restaurant_slug or " " in rec.restaurant_slug:
                raise ValidationError("Slug must not contain spaces.")
