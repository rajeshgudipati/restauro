from odoo import fields, models


class RestauroBomExtractionRun(models.Model):
    _name = "restauro.bom_extraction_run"
    _description = "BOM Extraction Run"
    _order = "started_at desc"

    menu_version_id = fields.Many2one(
        "restauro.menu_version", required=True, ondelete="cascade"
    )
    triggered_by = fields.Many2one("res.users", ondelete="set null")
    started_at = fields.Datetime()
    completed_at = fields.Datetime()
    total_items = fields.Integer(default=0)
    confirmed_count = fields.Integer(default=0)
    status = fields.Selection(
        [
            ("running", "Running"),
            ("completed", "Completed"),
            ("failed", "Failed"),
        ],
        default="running",
    )
    failure_reason = fields.Text()
    prompt_tokens = fields.Integer(default=0)
    completion_tokens = fields.Integer(default=0)
    latency_ms = fields.Integer(default=0)
