from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_food_supplier = fields.Boolean(string="Food Supplier", default=False)
    is_supply_vendor = fields.Boolean(string="Supply Vendor", default=False)
    supplier_category = fields.Selection(
        [
            ("produce", "Produce"),
            ("meat", "Meat & Seafood"),
            ("dairy", "Dairy & Eggs"),
            ("dry_goods", "Dry Goods & Pantry"),
            ("beverages", "Beverages"),
            ("supplies", "Non-Food Supplies"),
            ("other", "Other"),
        ],
        string="Supplier Category",
    )
    average_lead_time_days = fields.Integer(string="Avg Lead Time (days)")
    delivery_schedule = fields.Selection(
        [
            ("daily", "Daily"),
            ("mon_wed_fri", "Mon / Wed / Fri"),
            ("tue_thu", "Tue / Thu"),
            ("weekly", "Weekly"),
            ("on_demand", "On Demand"),
        ],
        string="Delivery Schedule",
    )
    minimum_order_value = fields.Monetary(
        string="Minimum Order Value",
        currency_field="currency_id",
    )
    api_integration_type = fields.Selection(
        [
            ("none", "None (Manual / Email)"),
            ("sysco", "Sysco EDI"),
            ("us_foods", "US Foods EDI"),
            ("csv", "CSV / SFTP"),
            ("email", "Email PO"),
        ],
        string="API Integration",
        default="none",
    )
