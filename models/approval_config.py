from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.safe_eval import safe_eval


class ApprovalConfig(models.Model):
    _name = "approval.config"
    _description = "Approval Config"
    _order = "id asc"

    name = fields.Char(required=True)
    category_id = fields.Many2one("approval.category", required=True, ondelete="restrict")
    model_id = fields.Many2one(related="category_id.model_id", store=True, readonly=True)
    # technical name of the model (e.g. "hr.leave"), needed by the visual domain editor in the form
    model_name = fields.Char(related="model_id.model", string="Model Name", readonly=True)

    active = fields.Boolean(default=True)
    domain_condition = fields.Char(default="[]")
    final_method_to_call = fields.Char(required=True)
    allow_self_approve = fields.Boolean(default=False)

    approval_line_ids = fields.One2many("approval.config.line", "config_id")

    @api.constrains("domain_condition")
    def _check_domain_condition(self):
        for rec in self:
            domain = rec._eval_domain_condition()
            if not isinstance(domain, (list, tuple)):
                raise ValidationError(_("domain_condition must be list/tuple."))

    def _eval_domain_condition(self):
        self.ensure_one()
        expr = (self.domain_condition or "[]").strip()
        try:
            return safe_eval(expr, {"uid": self.env.uid})
        except Exception as e:
            raise ValidationError(_("Invalid domain_condition: %s") % e)

    @api.model
    def find_for_record(self, record):
        if not record or not record.id:
            return self.browse()

        configs = self.search(
            [("active", "=", True), ("model_id.model", "=", record._name)],
            order="id asc",
        )

        for cfg in configs:
            domain = cfg._eval_domain_condition()
            if record.sudo().search_count([("id", "=", record.id)] + list(domain)) > 0:
                return cfg

        return self.browse()
