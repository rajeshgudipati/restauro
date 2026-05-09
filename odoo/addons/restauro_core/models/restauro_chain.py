from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RestauroChain(models.Model):
    _name = "restauro.chain"
    _description = "Restaurant Chain (multi-location group)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    _sql_constraints = [
        ("slug_unique", "UNIQUE(chain_slug)", "Chain slug must be unique."),
    ]

    name = fields.Char(string="Chain Name", required=True, tracking=True)
    chain_slug = fields.Char(
        string="Chain Slug",
        required=True,
        help="URL-safe identifier for this chain.",
    )
    country_id = fields.Many2one("res.country", string="Country")
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.ref("base.USD"),
    )
    plan = fields.Selection(
        [
            ("starter", "Starter"),
            ("pro", "Pro"),
            ("enterprise", "Enterprise"),
        ],
        default="starter",
        string="Plan",
    )
    subdomain = fields.Char(
        string="Subdomain",
        help="Public URL: {subdomain}.restauro.app",
    )
    industry_category = fields.Selection(
        [
            ("fast_casual", "Fast Casual"),
            ("fine_dining", "Fine Dining"),
            ("qsr", "QSR / Quick Service"),
            ("bar_grill", "Bar & Grill"),
            ("cafe", "Café / Bakery"),
            ("pizza", "Pizza"),
            ("casual_dining", "Casual Dining"),
            ("food_truck", "Food Truck"),
            ("other", "Other"),
        ],
        string="Industry Category",
    )
    logo_url = fields.Char(string="Logo URL")
    trial_ends_at = fields.Datetime(string="Trial Ends At")
    active = fields.Boolean(default=True)

    restaurant_ids = fields.One2many(
        "restauro.restaurant", "chain_id", string="Restaurants"
    )
    restaurant_count = fields.Integer(
        string="# Restaurants", compute="_compute_restaurant_count"
    )

    @api.depends("restaurant_ids")
    def _compute_restaurant_count(self):
        for rec in self:
            rec.restaurant_count = len(rec.restaurant_ids)

    @api.constrains("chain_slug")
    def _check_slug(self):
        for rec in self:
            if not rec.chain_slug or " " in rec.chain_slug:
                raise ValidationError("Chain slug must not contain spaces.")
