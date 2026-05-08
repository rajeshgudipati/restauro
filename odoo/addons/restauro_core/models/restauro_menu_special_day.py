from odoo import fields, models


class RestauroMenuSpecialDay(models.Model):
    _name = "restauro.menu_special_day"
    _description = "Menu Special Day Override"
    _order = "date"

    calendar_id = fields.Many2one(
        "restauro.menu_calendar", required=True, ondelete="cascade"
    )
    event_name = fields.Char(required=True)
    date = fields.Date(required=True)
    menu_version_id = fields.Many2one(
        "restauro.menu_version", ondelete="set null"
    )
