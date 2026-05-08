from odoo import fields, models


class RestauroVendorInvoice(models.Model):
    _name = "restauro.vendor_invoice"
    _description = "Vendor Invoice (OCR Inbox)"
    _order = "create_date desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    source = fields.Selection(
        [("email", "Email Ingest"), ("upload", "Manual Upload")],
        default="upload",
        required=True,
    )
    raw_file_url = fields.Char()
    invoice_number = fields.Char()
    vendor_name = fields.Char()
    invoice_date = fields.Date()
    due_date = fields.Date()
    grand_total = fields.Float(digits=(12, 2), default=0)
    extraction_method = fields.Selection(
        [
            ("pending", "Pending"),
            ("claude", "Claude Vision"),
            ("textract", "AWS Textract"),
            ("manual", "Manual Entry"),
        ],
        default="pending",
    )
    extraction_json = fields.Text()
    confidence = fields.Float(digits=(4, 3), default=0)
    po_match_id = fields.Many2one(
        "restauro.procurement_po", ondelete="set null", string="Matched PO"
    )
    approval_status = fields.Selection(
        [
            ("pending_extraction", "Pending Extraction"),
            ("extracted", "Extracted"),
            ("pending_approval", "Pending Approval"),
            ("pending_owner_approval", "Pending Owner Approval"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="pending_extraction",
        required=True,
    )
    manager_approved_by = fields.Many2one(
        "res.users", ondelete="set null", string="Approved by Manager"
    )
    manager_approved_at = fields.Datetime()
    owner_approved_by = fields.Many2one(
        "res.users", ondelete="set null", string="Approved by Owner"
    )
    owner_approved_at = fields.Datetime()
    odoo_move_id = fields.Many2one(
        "account.move", ondelete="set null", string="Vendor Bill"
    )
    line_ids = fields.One2many(
        "restauro.invoice_line_extraction", "vendor_invoice_id", "Extracted Lines"
    )


class RestauroInvoiceLineExtraction(models.Model):
    _name = "restauro.invoice_line_extraction"
    _description = "OCR-Extracted Invoice Line"
    _order = "vendor_invoice_id, id"

    vendor_invoice_id = fields.Many2one(
        "restauro.vendor_invoice", required=True, ondelete="cascade"
    )
    description = fields.Char(required=True)
    qty = fields.Float(digits=(12, 4), default=1)
    unit_price = fields.Float(digits=(12, 4), default=0)
    total = fields.Float(digits=(12, 2), default=0)
    matched_po_line_id = fields.Many2one(
        "restauro.procurement_po_line", ondelete="set null"
    )
    discrepancy_flag = fields.Boolean(default=False)
    discrepancy_pct = fields.Float(digits=(8, 2), default=0)
