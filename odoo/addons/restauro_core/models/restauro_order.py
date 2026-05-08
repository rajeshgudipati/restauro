from odoo import fields, models


class RestauroOrder(models.Model):
    _name = "restauro.order"
    _description = "POS Order"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    order_number = fields.Char(required=True)
    table_id = fields.Many2one("restauro.table", ondelete="set null")
    server_id = fields.Many2one("res.users", ondelete="set null")
    shift_id = fields.Many2one("restauro.shift", ondelete="set null")
    guest_count = fields.Integer(default=1)
    status = fields.Selection(
        [
            ("placed", "Placed"),
            ("in_prep", "In Preparation"),
            ("ready", "Ready"),
            ("served", "Served"),
            ("closed", "Closed"),
        ],
        default="placed",
        required=True,
    )
    subtotal = fields.Float(digits=(12, 2))
    tax = fields.Float(digits=(12, 2))
    total = fields.Float(digits=(12, 2))
    payment_status = fields.Selection(
        [("pending", "Pending"), ("paid", "Paid")], default="pending"
    )
    amount_tendered = fields.Float(digits=(12, 2))
    change_due = fields.Float(digits=(12, 2))
    item_ids = fields.One2many("restauro.order_item", "order_id", "Items")


class RestauroOrderItem(models.Model):
    _name = "restauro.order_item"
    _description = "POS Order Item"

    order_id = fields.Many2one(
        "restauro.order", required=True, ondelete="cascade"
    )
    menu_item_id = fields.Many2one("restauro.menu_item", ondelete="set null")
    item_name = fields.Char(required=True)
    quantity = fields.Integer(default=1)
    unit_price = fields.Float(digits=(12, 2))
    modifiers_json = fields.Text()
    status = fields.Selection(
        [
            ("pending", "Pending"),
            ("in_prep", "In Preparation"),
            ("ready", "Ready"),
            ("voided", "Voided"),
        ],
        default="pending",
    )
    sent_at = fields.Datetime()
    void_reason = fields.Char()


class RestauroModifierGroup(models.Model):
    _name = "restauro.modifier_group"
    _description = "Item Modifier Group"

    menu_item_id = fields.Many2one(
        "restauro.menu_item", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True)
    min_select = fields.Integer(default=0)
    max_select = fields.Integer(default=1)
    option_ids = fields.One2many(
        "restauro.modifier_option", "group_id", "Options"
    )


class RestauroModifierOption(models.Model):
    _name = "restauro.modifier_option"
    _description = "Modifier Option"

    group_id = fields.Many2one(
        "restauro.modifier_group", required=True, ondelete="cascade"
    )
    name = fields.Char(required=True)
    price_delta = fields.Float(digits=(12, 2), default=0.0)
