from odoo import fields, models


class RestauroMrocurementPo(models.Model):
    _name = "restauro.procurement_po"
    _description = "AI-Generated Purchase Order"
    _order = "create_date desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    vendor_id = fields.Many2one(
        "res.partner", required=True, ondelete="restrict", string="Vendor"
    )
    po_number = fields.Char(required=True)
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("approved", "Approved"),
            ("sent", "Sent to Vendor"),
            ("received", "Received"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
    )
    needed_by_date = fields.Date()
    total_amount = fields.Float(digits=(12, 2), default=0)
    approved_by = fields.Many2one("res.users", ondelete="set null")
    approved_at = fields.Datetime()
    email_sent_at = fields.Datetime()
    lines = fields.One2many("restauro.procurement_po_line", "po_id")


class RestauroMrocurementPoLine(models.Model):
    _name = "restauro.procurement_po_line"
    _description = "Purchase Order Line"
    _order = "po_id, id"

    po_id = fields.Many2one(
        "restauro.procurement_po", required=True, ondelete="cascade"
    )
    ingredient_name = fields.Char(required=True)
    product_id = fields.Many2one("product.product", ondelete="set null")
    quantity = fields.Float(digits=(12, 4), required=True)
    unit = fields.Char(required=True)
    unit_price = fields.Float(digits=(12, 4), default=0)
    total_price = fields.Float(
        digits=(12, 2), compute="_compute_total", store=True
    )

    def _compute_total(self):
        for rec in self:
            rec.total_price = rec.quantity * rec.unit_price
