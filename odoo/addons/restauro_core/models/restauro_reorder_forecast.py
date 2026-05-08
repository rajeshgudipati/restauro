from odoo import fields, models


class RestauroReorderForecast(models.Model):
    _name = "restauro.reorder_forecast"
    _description = "Reorder Forecast"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.template", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    forecast_date = fields.Date(required=True)
    projected_stock = fields.Float(digits=(12, 4))
    projected_need = fields.Float(digits=(12, 4))
    days_to_stockout = fields.Float(digits=(6, 2))
    suggested_order_qty = fields.Float(digits=(12, 4))
    action_taken = fields.Selection(
        [
            ("pending", "Pending"),
            ("draft_po_created", "Draft PO Created"),
            ("no_action", "No Action Needed"),
        ],
        default="pending",
    )


class RestauroStockLevel(models.Model):
    _name = "restauro.stock_level"
    _description = "Live Stock Level per Ingredient"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.template", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    current_qty = fields.Float(digits=(12, 4), default=0)
    unit = fields.Char(required=True)
    par_level = fields.Float(digits=(12, 4), default=0)
    reorder_point = fields.Float(digits=(12, 4), default=0)
    lead_time_days = fields.Integer(default=3)
    safety_days = fields.Integer(default=2)
    shelf_life_days = fields.Integer()
    last_updated = fields.Datetime()
