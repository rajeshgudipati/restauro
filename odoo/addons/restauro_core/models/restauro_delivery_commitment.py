from odoo import fields, models


class RestauroDeliveryCommitment(models.Model):
    _name = "restauro.delivery_commitment"
    _description = "Vendor Delivery Commitment"
    _order = "requested_date"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    po_id = fields.Many2one(
        "restauro.procurement_po", required=True, ondelete="cascade"
    )
    vendor_id = fields.Many2one(
        "res.partner", required=True, ondelete="restrict"
    )
    requested_date = fields.Date(required=True)
    confirmed_date = fields.Date()
    status = fields.Selection(
        [
            ("pending", "Pending"),
            ("confirmed", "Confirmed"),
            ("missed", "Missed"),
        ],
        default="pending",
    )
