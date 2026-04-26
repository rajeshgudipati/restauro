from odoo import fields, models


class RestauroSupplyRatio(models.Model):
    _name = "restauro.supply_ratio"
    _description = "Non-Food Supply Ratio per Cover / Order"
    _rec_name = "product_id"

    restaurant_id = fields.Many2one(
        "restauro.restaurant",
        string="Restaurant",
        ondelete="cascade",
    )
    product_id = fields.Many2one(
        "product.template",
        string="Supply Item",
        required=True,
        domain=[("is_supply", "=", True)],
    )
    ratio_per_cover = fields.Float(
        string="Units per Cover",
        digits=(12, 4),
        default=0.0,
        help="How many units of this supply are used per guest cover.",
    )
    ratio_per_order = fields.Float(
        string="Units per Order",
        digits=(12, 4),
        default=0.0,
        help="How many units are used per order ticket (independent of cover count).",
    )
    buffer_pct = fields.Float(
        string="Buffer %",
        default=10.0,
        help="Safety buffer added on top of the calculated quantity.",
    )
    notes = fields.Char(string="Notes")
