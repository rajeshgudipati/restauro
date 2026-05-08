from odoo import fields, models


class RestauroTimesheetEntry(models.Model):
    _name = "restauro.timesheet_entry"
    _description = "Staff Time Clock Entry"
    _order = "clock_in desc"

    staff_id = fields.Many2one(
        "restauro.staff", required=True, ondelete="cascade"
    )
    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    clock_in = fields.Datetime(required=True)
    clock_out = fields.Datetime()
    break_minutes = fields.Integer(default=0)
    paid_break = fields.Boolean(default=False)
    total_hours = fields.Float(digits=(6, 2))
    week_start = fields.Date()
    approved_by = fields.Many2one("res.users", ondelete="set null")
    locked_at = fields.Datetime()

    @property
    def is_locked(self):
        return bool(self.locked_at)
