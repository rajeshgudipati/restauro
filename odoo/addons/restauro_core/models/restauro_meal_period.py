from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RestauroMealPeriod(models.Model):
    _name = "restauro.meal_period"
    _description = "Meal Period (Breakfast / Lunch / Dinner / etc.)"
    _rec_name = "name"
    _order = "start_time"

    restaurant_id = fields.Many2one(
        "restauro.restaurant",
        string="Restaurant",
        required=True,
        ondelete="cascade",
    )
    name = fields.Selection(
        [
            ("breakfast", "Breakfast"),
            ("brunch", "Brunch"),
            ("lunch", "Lunch"),
            ("dinner", "Dinner"),
            ("continuous", "Continuous (All Day)"),
            ("late_night", "Late Night"),
        ],
        string="Meal Period",
        required=True,
    )
    start_time = fields.Float(
        string="Start Time (24h)",
        help="e.g. 11.5 = 11:30 AM",
    )
    end_time = fields.Float(
        string="End Time (24h)",
        help="e.g. 14.0 = 2:00 PM",
    )
    avg_covers_weekday = fields.Integer(
        string="Avg Covers — Weekday",
        default=0,
    )
    avg_covers_weekend = fields.Integer(
        string="Avg Covers — Weekend",
        default=0,
    )
    service_style = fields.Selection(
        [
            ("plated", "Plated Table Service"),
            ("buffet", "Buffet"),
            ("counter", "Counter / Quick Service"),
            ("takeout", "Takeout / Delivery"),
        ],
        string="Service Style",
        default="plated",
    )
    is_active = fields.Boolean(string="Active", default=True)

    @api.constrains("avg_covers_weekday", "avg_covers_weekend")
    def _check_covers(self):
        for rec in self:
            if rec.avg_covers_weekday < 0 or rec.avg_covers_weekend < 0:
                raise ValidationError("Cover counts cannot be negative.")

    def name_get(self):
        result = []
        names = dict(self._fields["name"].selection)
        for rec in self:
            label = f"{names.get(rec.name, rec.name)} ({rec.restaurant_id.name})"
            result.append((rec.id, label))
        return result
