from odoo import fields, models


class RestauroMenuCalendar(models.Model):
    _name = "restauro.menu_calendar"
    _description = "Menu Calendar Entry"
    _order = "starts_on desc, priority desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    menu_version_id = fields.Many2one(
        "restauro.menu_version", required=True, ondelete="cascade"
    )
    starts_on = fields.Date(required=True)
    ends_on = fields.Date(required=True)
    calendar_type = fields.Selection(
        [
            ("regular", "Regular"),
            ("weekend", "Weekend"),
            ("holiday", "Holiday"),
            ("special_event", "Special Event"),
        ],
        required=True,
        default="regular",
    )
    # JSON array of weekday ints: 0=Mon … 6=Sun. NULL means all days.
    applies_to_days = fields.Char()
    # Higher priority wins when multiple entries overlap the same date.
    priority = fields.Integer(default=10)
    special_days = fields.One2many(
        "restauro.menu_special_day", "calendar_id", string="Special Days"
    )
