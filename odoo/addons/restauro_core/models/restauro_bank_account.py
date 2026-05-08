from odoo import fields, models


class RestauroBankAccount(models.Model):
    _name = "restauro.bank_account"
    _description = "Plaid-Linked Bank Account"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    plaid_item_id = fields.Char()
    # Token stored encrypted at rest; never exposed via API
    plaid_access_token_encrypted = fields.Char()
    account_name = fields.Char()
    account_mask = fields.Char(size=4)
    last_balance = fields.Float(digits=(14, 2), default=0)
    balance_updated_at = fields.Datetime()
