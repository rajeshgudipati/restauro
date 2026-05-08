from odoo import fields, models


class RestauroReceivingSession(models.Model):
    _name = "restauro.receiving_session"
    _description = "Delivery Receiving Session"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    po_id = fields.Many2one("restauro.procurement_po", ondelete="set null")
    received_by = fields.Many2one("res.users", ondelete="set null")
    started_at = fields.Datetime()
    completed_at = fields.Datetime()
    status = fields.Selection(
        [("open", "Open"), ("completed", "Completed"), ("cancelled", "Cancelled")],
        default="open",
        required=True,
    )
    scan_method = fields.Selection(
        [("barcode", "Barcode"), ("manual", "Manual"), ("ocr", "OCR")],
        default="manual",
    )
    scan_ids = fields.One2many("restauro.receiving_scan", "session_id", "Scans")


class RestauroReceivingScan(models.Model):
    _name = "restauro.receiving_scan"
    _description = "Individual Receiving Scan"

    session_id = fields.Many2one(
        "restauro.receiving_session", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.template", ondelete="set null")
    ingredient_name = fields.Char(required=True)
    scanned_qty = fields.Float(required=True)
    unit = fields.Char(required=True)
    lot_number = fields.Char()
    expiry_date = fields.Date()
    matched_po_line_id = fields.Many2one(
        "restauro.procurement_po_line", ondelete="set null"
    )
    discrepancy_flag = fields.Boolean(default=False)
