from odoo import fields, models


class RestauroProductTaxCode(models.Model):
    _name = "restauro.product_tax_code"
    _description = "Product Category → Tax Code Mapping"
    _order = "product_category_name"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    product_category_id = fields.Many2one(
        "product.category", ondelete="set null", string="Product Category"
    )
    product_category_name = fields.Char(required=True)
    avalara_tax_code = fields.Char()
    taxjar_tax_code = fields.Char()
