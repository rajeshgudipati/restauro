from odoo import fields, models


class RestauroMenuCategory(models.Model):
    _name = "restauro.menu_category"
    _description = "Menu Category"
    _order = "display_order, name"

    menu_version_id = fields.Many2one(
        "restauro.menu_version", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True)
    display_order = fields.Integer(default=10)

    item_ids = fields.One2many(
        "restauro.menu_item", "category_id", string="Items"
    )
