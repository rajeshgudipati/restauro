from odoo import fields, models


class RestauroQuantityPlan(models.Model):
    _name = "restauro.quantity_plan"
    _description = "Ingredient Quantity Plan"
    _order = "plan_period_start desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    plan_period_start = fields.Date(required=True)
    plan_period_end = fields.Date(required=True)
    status = fields.Selection(
        [("draft", "Draft"), ("confirmed", "Confirmed")], default="draft"
    )
    lines = fields.One2many("restauro.quantity_plan_line", "plan_id")


class RestauroQuantityPlanLine(models.Model):
    _name = "restauro.quantity_plan_line"
    _description = "Quantity Plan Line"
    _order = "week_start, ingredient_name"

    plan_id = fields.Many2one(
        "restauro.quantity_plan", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.product", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    week_start = fields.Date(required=True)
    quantity_needed = fields.Float(digits=(12, 4), required=True)
    unit = fields.Char(required=True)
    current_stock = fields.Float(digits=(12, 4), default=0)
    net_to_order = fields.Float(
        digits=(12, 4), compute="_compute_net_to_order", store=True
    )

    def _compute_net_to_order(self):
        for rec in self:
            rec.net_to_order = max(0.0, rec.quantity_needed - rec.current_stock)
