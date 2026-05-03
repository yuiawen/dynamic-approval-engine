from odoo import models, fields

class ApprovalCategory(models.Model):
    _name = "approval.category"
    _description = "Approval Category"

    name = fields.Char(required=True)
    model_id = fields.Many2one("ir.model", required=True, ondelete="cascade", index=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("uniq_category_model", "unique(model_id)", "Only one category per model."),
    ]