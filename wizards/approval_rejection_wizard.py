from odoo import models, fields, _
from odoo.exceptions import UserError


class ApprovalRejectionWizard(models.TransientModel):
    _name = 'approval.rejection.wizard'
    _description = 'Approval Rejection Wizard'

    reason = fields.Text(string="Rejection Reason", required=True)

    def action_confirm_reject(self):
        self.ensure_one()

        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')

        if not active_model or not active_id:
            raise UserError(_("Context active_model/active_id tidak ditemukan."))

        # Case 1: Wizard dipanggil dari approval.request (TRD flow)
        if active_model == 'approval.request':
            req = self.env['approval.request'].browse(active_id)
            if not req.exists():
                raise UserError(_("Approval Request tidak ditemukan."))
            req.process_approval_step(self.env.user, 'reject', notes=self.reason)
            return {'type': 'ir.actions.client', 'tag': 'reload'}

        # Case 2 (fallback): Wizard dipanggil dari dokumen sumber yang punya approval_request_id
        record = self.env[active_model].browse(active_id)
        if not record.exists():
            raise UserError(_("Dokumen tidak ditemukan."))

        if hasattr(record, 'approval_request_id') and record.approval_request_id:
            record.approval_request_id.process_approval_step(self.env.user, 'reject', notes=self.reason)
            return {'type': 'ir.actions.client', 'tag': 'reload'}

        raise UserError(_("Dokumen ini tidak terhubung dengan Approval Request."))
