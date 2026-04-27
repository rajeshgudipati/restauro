from odoo import api, fields, models


class RestauroMenuItem(models.Model):
    _name = "restauro.menu_item"
    _description = "Menu Item"
    _order = "category_id, name"

    category_id = fields.Many2one(
        "restauro.menu_category", required=True, ondelete="cascade"
    )
    menu_version_id = fields.Many2one(
        related="category_id.menu_version_id", store=True
    )
    restaurant_id = fields.Many2one(
        related="category_id.menu_version_id.restaurant_id", store=True
    )

    name = fields.Char(required=True)
    description = fields.Text()
    price = fields.Float(digits=(12, 2))
    allergens_json = fields.Text(
        string="Allergens",
        help='JSON array e.g. ["gluten", "dairy"]',
    )
    dietary_flags_json = fields.Text(
        string="Dietary Flags",
        help='JSON array e.g. ["vegan", "gluten-free"]',
    )
    image_url = fields.Char(string="Image URL")

    @api.depends("name")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = rec.name
