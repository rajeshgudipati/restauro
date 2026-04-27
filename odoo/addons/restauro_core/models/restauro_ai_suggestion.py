from odoo import fields, models


class RestauroAiSuggestion(models.Model):
    _name = "restauro.ai_suggestion"
    _description = "Claude API Call Log"
    _order = "create_date desc"

    agent_name = fields.Char(required=True)
    model = fields.Char(required=True)
    prompt_tokens = fields.Integer()
    completion_tokens = fields.Integer()
    cache_hit = fields.Boolean(default=False)
    latency_ms = fields.Integer()
    create_date = fields.Datetime(readonly=True)
