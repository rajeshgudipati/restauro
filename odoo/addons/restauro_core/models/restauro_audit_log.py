from odoo import fields, models


class RestauroAuditLog(models.Model):
    _name = "restauro.audit_log"
    _description = "Immutable Audit Log"
    _order = "timestamp desc"

    # Prevent updates and deletes — audit records are immutable
    def write(self, vals):
        raise ValueError("Audit log records are immutable.")

    def unlink(self):
        raise ValueError("Audit log records cannot be deleted.")

    user_id = fields.Many2one("res.users", required=True)
    restaurant_id = fields.Many2one(
        "restauro.restaurant", string="Restaurant", ondelete="set null"
    )
    action = fields.Char(required=True)
    target_model = fields.Char()
    target_id = fields.Integer()
    before_json = fields.Text()
    after_json = fields.Text()
    reason = fields.Char(help="Required for sensitive actions (voids, comps).")
    timestamp = fields.Datetime(
        default=fields.Datetime.now, required=True, readonly=True
    )
