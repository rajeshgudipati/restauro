from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    is_ingredient = fields.Boolean(string="Ingredient", default=False)
    is_menu_item = fields.Boolean(string="Menu Item", default=False)
    is_supply = fields.Boolean(string="Non-Food Supply", default=False)
    supply_subcategory = fields.Selection(
        [
            ("disposables", "Disposables"),
            ("smallwares", "Smallwares"),
            ("cleaning", "Cleaning"),
            ("packaging", "Packaging"),
            ("other", "Other"),
        ],
        string="Supply Subcategory",
    )
    storage_type = fields.Selection(
        [
            ("ambient", "Ambient / Dry"),
            ("refrigerated", "Refrigerated"),
            ("frozen", "Frozen"),
        ],
        string="Storage Type",
    )
    shelf_life_days = fields.Integer(string="Shelf Life (days)")
    par_level = fields.Float(string="Par Level", digits=(12, 3))
    reorder_point = fields.Float(string="Reorder Point", digits=(12, 3))
    ai_generated = fields.Boolean(string="AI Generated", default=False)
