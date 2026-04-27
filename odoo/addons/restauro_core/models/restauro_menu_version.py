from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RestauroMenuVersion(models.Model):
    _name = "restauro.menu_version"
    _description = "Menu Version"
    _order = "effective_from desc"

    name = fields.Char(required=True)
    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    status = fields.Selection(
        [("draft", "Draft"), ("active", "Active"), ("archived", "Archived")],
        default="draft",
        required=True,
    )
    effective_from = fields.Date()
    effective_to = fields.Date()
    activated_by = fields.Many2one("res.users", readonly=True)
    activated_at = fields.Datetime(readonly=True)

    category_ids = fields.One2many(
        "restauro.menu_category", "menu_version_id", string="Categories"
    )

    @api.constrains("status", "restaurant_id")
    def _check_single_active(self):
        for rec in self:
            if rec.status == "active":
                others = self.search([
                    ("restaurant_id", "=", rec.restaurant_id.id),
                    ("status", "=", "active"),
                    ("id", "!=", rec.id),
                ])
                if others:
                    raise ValidationError(
                        "Only one menu version can be active at a time."
                    )

    def action_activate(self):
        """Archive the current active version and activate this one."""
        for rec in self:
            active = self.search([
                ("restaurant_id", "=", rec.restaurant_id.id),
                ("status", "=", "active"),
            ])
            active.write({
                "status": "archived",
                "effective_to": fields.Date.today(),
            })
            rec.write({
                "status": "active",
                "effective_from": fields.Date.today(),
                "activated_by": self.env.user.id,
                "activated_at": fields.Datetime.now(),
            })
            # Audit log
            self.env["restauro.audit_log"].create({
                "user_id": self.env.user.id,
                "action": "menu.version.activate",
                "target_model": "restauro.menu_version",
                "target_id": rec.id,
                "after_json": f'{{"version_id": {rec.id}, "name": "{rec.name}"}}',
            })
