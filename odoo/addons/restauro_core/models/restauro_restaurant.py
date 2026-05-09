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

    chain_id = fields.Many2one(
        "restauro.chain",
        string="Chain",
        ondelete="set null",
        index=True,
    )
    cuisine_type = fields.Selection(
        [
            ("american", "American"),
            ("italian", "Italian"),
            ("mexican", "Mexican"),
            ("asian", "Asian"),
            ("mediterranean", "Mediterranean"),
            ("french", "French"),
            ("indian", "Indian"),
            ("seafood", "Seafood"),
            ("steakhouse", "Steakhouse"),
            ("cafe", "Café / Bakery"),
            ("bar", "Bar / Gastropub"),
            ("pizza", "Pizza"),
            ("other", "Other"),
        ],
        string="Cuisine Type",
    )
    onboarding_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("meal_periods", "Meal Periods Set"),
            ("serviceware", "Serviceware Reviewed"),
            ("complete", "Complete"),
        ],
        default="draft",
        string="Onboarding Status",
        tracking=True,
    )
    supply_ratio_ids = fields.One2many(
        "restauro.supply_ratio", "restaurant_id", string="Supply Ratios"
    )
    meal_period_ids = fields.One2many(
        "restauro.meal_period", "restaurant_id", string="Meal Periods"
    )
    serviceware_requirement_ids = fields.One2many(
        "restauro.serviceware_requirement", "restaurant_id", string="Serviceware Requirements"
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
