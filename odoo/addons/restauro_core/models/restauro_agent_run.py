from odoo import fields, models


class RestauroAgentRun(models.Model):
    _name = "restauro.agent_run"
    _description = "AI Agent Execution Log"
    _order = "started_at desc"

    agent_name = fields.Char(string="Agent", required=True)
    status = fields.Selection(
        [
            ("pending", "Pending"),
            ("running", "Running"),
            ("success", "Success"),
            ("failed", "Failed"),
        ],
        string="Status",
        required=True,
        default="pending",
    )
    input_json = fields.Text(string="Input")
    output_json = fields.Text(string="Output")
    error_message = fields.Text(string="Error")
    started_at = fields.Datetime(string="Started At")
    completed_at = fields.Datetime(string="Completed At")
    duration_ms = fields.Integer(
        string="Duration (ms)",
        compute="_compute_duration",
        store=True,
    )
    input_tokens = fields.Integer(string="Input Tokens")
    output_tokens = fields.Integer(string="Output Tokens")
    cost_usd = fields.Float(string="Cost (USD)", digits=(12, 6))
    restaurant_id = fields.Many2one("restauro.restaurant", string="Restaurant")

    def _compute_duration(self):
        for rec in self:
            if rec.started_at and rec.completed_at:
                delta = rec.completed_at - rec.started_at
                rec.duration_ms = int(delta.total_seconds() * 1000)
            else:
                rec.duration_ms = 0
