from odoo import fields, models


class RestauroMenuBomLine(models.Model):
    _name = "restauro.menu_bom_line"
    _description = "Menu Item BOM Line"
    _order = "menu_item_id, id"

    menu_version_id = fields.Many2one(
        "restauro.menu_version", required=True, ondelete="cascade"
    )
    menu_item_id = fields.Many2one(
        "restauro.menu_item", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.product", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    quantity_per_portion = fields.Float(digits=(12, 4), required=True)
    unit = fields.Char(required=True)
    wastage_factor = fields.Float(default=1.0, digits=(12, 3))
    net_quantity_per_portion = fields.Float(
        compute="_compute_net_qty", store=True, digits=(12, 4)
    )
    ai_confidence = fields.Float(digits=(4, 3))
    chef_confirmed = fields.Boolean(default=False)
    confirmed_by = fields.Many2one("res.users", ondelete="set null")
    confirmed_at = fields.Datetime()

    def _compute_net_qty(self):
        for rec in self:
            rec.net_quantity_per_portion = (
                rec.quantity_per_portion * rec.wastage_factor
            )
