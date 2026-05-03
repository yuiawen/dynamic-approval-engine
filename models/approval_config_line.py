from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class ApprovalConfigLine(models.Model):
    _name = "approval.config.line"
    _description = "Approval Config Line"
    _order = "config_id, sequence, id"

    config_id = fields.Many2one("approval.config", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(required=True, default=1)

    approver_type = fields.Selection(
        [
            ("specific_user", "Specific User"),
            ("hierarchy", "Hierarchy"),
            ("job_position", "Job Position"),
        ],
        required=True,
        default="hierarchy",
    )

    user_id = fields.Many2one("res.users", ondelete="restrict")
    hierarchy_level = fields.Integer(default=1)
    job_id = fields.Many2one("hr.job", ondelete="restrict")
    min_amount = fields.Float(default=0.0)

    _sql_constraints = [
        ("uniq_seq", "unique(config_id, sequence)", "Sequence must be unique per config."),
    ]

    @api.constrains("approver_type", "user_id", "hierarchy_level", "job_id", "min_amount")
    def _check_params(self):
        for line in self:
            if line.min_amount < 0:
                raise ValidationError(_("min_amount cannot be negative."))
            if line.approver_type == "specific_user" and not line.user_id:
                raise ValidationError(_("user_id required for specific_user."))
            if line.approver_type == "hierarchy" and (line.hierarchy_level or 0) < 1:
                raise ValidationError(_("hierarchy_level must be >= 1."))
            if line.approver_type == "job_position" and not line.job_id:
                raise ValidationError(_("job_id required for job_position."))
