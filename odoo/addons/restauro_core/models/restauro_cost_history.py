from odoo import fields, models


class RestauroCostHistory(models.Model):
    _name = "restauro.cost_history"
    _description = "Ingredient Price Change Log"
    _order = "date desc"

    product_id = fields.Many2one(
        "product.product",
        string="Ingredient",
        required=True,
        domain=[("is_ingredient", "=", True)],
        ondelete="cascade",
    )
    date = fields.Date(string="Effective Date", required=True, default=fields.Date.today)
    unit_price = fields.Float(string="Unit Price", required=True, digits=(12, 4))
    currency_id = fields.Many2one(
        "res.currency",
        default=lambda self: self.env.ref("base.USD"),
    )
    supplier_id = fields.Many2one(
        "res.partner",
        string="Supplier",
        domain=[("is_food_supplier", "=", True)],
    )
    source = fields.Selection(
        [
            ("manual", "Manual Entry"),
            ("ai_extracted", "AI Extracted"),
            ("vendor_catalog", "Vendor Catalog"),
        ],
        string="Source",
        default="manual",
        required=True,
    )
    notes = fields.Char(string="Notes")
