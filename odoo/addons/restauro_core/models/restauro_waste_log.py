from odoo import fields, models


class RestauroWasteLog(models.Model):
    _name = "restauro.waste_log"
    _description = "Ingredient Waste Log"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.template", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    quantity = fields.Float(required=True)
    unit = fields.Char(required=True)
    reason = fields.Selection(
        [
            ("spoilage", "Spoilage"),
            ("overprep", "Over-Preparation"),
            ("dropped", "Dropped / Damaged"),
            ("expired", "Expired"),
        ],
        required=True,
    )
    recorded_by = fields.Many2one("res.users", ondelete="set null")
    timestamp = fields.Datetime(default=fields.Datetime.now)
    estimated_cost = fields.Float(digits=(12, 4))
