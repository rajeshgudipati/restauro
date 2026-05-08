from odoo import fields, models


class RestauroFloorPlan(models.Model):
    _name = "restauro.floor_plan"
    _description = "Restaurant Floor Plan"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True, default="Main Floor")
    layout_json = fields.Text()
    table_ids = fields.One2many("restauro.table", "floor_plan_id", "Tables")


class RestauroTable(models.Model):
    _name = "restauro.table"
    _description = "Floor Plan Table"

    floor_plan_id = fields.Many2one(
        "restauro.floor_plan", required=True, ondelete="cascade"
    )
    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    label = fields.Char(required=True)
    seats = fields.Integer(default=4)
    section = fields.Char(default="Main")
    status = fields.Selection(
        [
            ("open", "Open"),
            ("seated", "Seated"),
            ("ordered", "Ordered"),
            ("served", "Served"),
            ("bill_requested", "Bill Requested"),
            ("dirty", "Needs Cleaning"),
        ],
        default="open",
        required=True,
    )
    current_order_id = fields.Many2one("restauro.order", ondelete="set null")
