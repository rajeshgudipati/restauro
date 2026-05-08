from odoo import fields, models


class RestauroVendorPriceQuote(models.Model):
    _name = "restauro.vendor_price_quote"
    _description = "Vendor Price Quote"
    _order = "ingredient_name, quoted_price"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    supplier_id = fields.Many2one(
        "res.partner", required=True, ondelete="cascade", string="Vendor"
    )
    product_id = fields.Many2one("product.product", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    sku = fields.Char()
    quoted_price = fields.Float(digits=(12, 4), required=True)
    unit = fields.Char(required=True)
    min_order_qty = fields.Float(digits=(12, 2), default=1.0)
    lead_time_days = fields.Integer(default=1)
    source = fields.Selection(
        [("upload", "Catalog Upload"), ("manual", "Manual Entry")], default="upload"
    )
    quoted_at = fields.Datetime(required=True)
    is_locked = fields.Boolean(default=False)
