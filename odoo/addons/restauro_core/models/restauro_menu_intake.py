from odoo import fields, models


class RestauroMenuIntake(models.Model):
    _name = "restauro.menu_intake"
    _description = "Menu Intake (Upload + Validation)"
    _order = "create_date desc"

    restaurant_id = fields.Many2one(
        "restauro.restaurant", required=True, ondelete="cascade"
    )
    input_type = fields.Selection(
        [("text", "Text Paste"), ("pdf", "PDF Upload")],
        required=True,
        default="text",
    )
    # Raw content: text stored inline; PDF stored in R2/S3 (url below)
    raw_content = fields.Text(string="Raw Text")
    raw_content_url = fields.Char(string="File URL")

    parsed_json = fields.Text(string="Parsed Menu JSON")
    validation_score = fields.Integer(string="Validation Score", default=0)
    validation_flags_json = fields.Text(string="Validation Flags JSON")

    status = fields.Selection(
        [
            ("pending", "Pending"),
            ("parsed", "Parsed"),
            ("validated", "Validated"),
            ("approved", "Approved"),
            ("failed", "Failed"),
        ],
        default="pending",
        required=True,
    )
    failure_reason = fields.Text(string="Failure Reason")
    menu_version_id = fields.Many2one(
        "restauro.menu_version",
        string="Menu Version",
        readonly=True,
    )
    celery_task_id = fields.Char(string="Celery Task ID", readonly=True)
