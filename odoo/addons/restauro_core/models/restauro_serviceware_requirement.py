from odoo import fields, models


class RestauroServicewareRequirement(models.Model):
    _name = "restauro.serviceware_requirement"
    _description = "Calculated Serviceware / Smallware Requirement"
    _rec_name = "item_name"
    _order = "item_category, item_name"

    restaurant_id = fields.Many2one(
        "restauro.restaurant",
        string="Restaurant",
        required=True,
        ondelete="cascade",
    )
    item_name = fields.Char(string="Item", required=True)
    item_category = fields.Selection(
        [
            ("smallware", "Smallware (Plates, Bowls)"),
            ("flatware", "Flatware (Cutlery)"),
            ("glassware", "Glassware"),
            ("linen", "Linen"),
            ("disposable", "Disposable"),
        ],
        string="Category",
        required=True,
    )
    is_reusable = fields.Boolean(string="Reusable", default=True)
    quantity_recommended = fields.Integer(string="Recommended Qty")
    quantity_minimum = fields.Integer(string="Minimum Qty")
    par_level = fields.Integer(
        string="Par Level",
        help="Reorder trigger — replenish when stock falls below this.",
    )
    unit = fields.Char(
        string="Unit",
        default="units",
        help="'units' for reusable stock; 'per day' for disposable order quantity.",
    )
    calculation_basis = fields.Text(string="Calculation Basis")
    confirmed = fields.Boolean(string="Confirmed", default=False)
    confirmed_at = fields.Datetime(string="Confirmed At")
    confirmed_by = fields.Many2one("res.users", string="Confirmed By")
