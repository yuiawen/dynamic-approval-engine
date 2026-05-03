from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class ApprovalMixin(models.AbstractModel):
    _name = 'approval.mixin'
    _description = 'Abstract Mixin for Dynamic Approval'

    approval_request_id = fields.Many2one('approval.request', string='Approval Request', copy=False)
    approval_state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='Approval Status', default='draft', copy=False, tracking=True)

    is_approver = fields.Boolean(compute='_compute_is_approver', string='Is Current Approver')

    def _compute_is_approver(self):
        for record in self:
            if record.approval_request_id and record.approval_state == 'pending':
                current_step_user = record.approval_request_id.get_current_approver_user()
                record.is_approver = current_step_user == self.env.user
            else:
                record.is_approver = False

    def action_request_approval(self):
        self.ensure_one()

        approval_config = self._get_approval_config()
        if not approval_config:
            raise ValidationError(_("Tidak ditemukan konfigurasi approval yang cocok untuk dokumen ini."))

        request = self.env['approval.request'].with_context(approval_engine_create=True).create({
            'res_model': self._name,
            'res_id': self.id,
            'requester_id': self.env.user.id,          # akan dipaksa di create() jika bukan manager
            'approval_config_id': approval_config.id,  # akan divalidasi di create()
            'state': 'pending',
            'current_step': 1,
        })

        self.env['approval.history'].create({
            'request_id': request.id,
            'user_id': self.env.user.id,
            'action': 'submit',
            'notes': _('Request submitted'),
            'role_at_approval': request._snapshot_role(self.env.user),
        })

        current_approver = request.get_current_approver_user()
        request._subscribe_users([self.env.user, current_approver])
        body = _("<b>Submitted</b> by %s. Current approver: %s") % (
            self.env.user.display_name,
            (current_approver.display_name if current_approver else '-')
        )
        request.message_post(body=body, subtype_xmlid='mail.mt_comment')
        request._message_post_source(body)

        if current_approver:
            request._schedule_todo_activity(
                current_approver,
                summary=_('Approval Needed'),
                note=_('Please approve step 1 for %s (%s #%s).')
                % (request.display_name, request.res_model, request.res_id),
            )

        self.write({
            'approval_request_id': request.id,
            'approval_state': 'pending'
        })

    def _get_approval_config(self):
        configs = self.env['approval.config'].find_for_record(self)
        return configs if configs else False

    def action_approve_step(self):
        self.ensure_one()
        if not self.approval_request_id:
            return

        is_finished = self.approval_request_id.process_approval_step(self.env.user, 'approve')
        if is_finished:
            self.write({'approval_state': 'approved'})

    def action_reject_step(self):
        self.ensure_one()
        return {
            'name': _('Reject Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'approval.rejection.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_res_model': self._name,
                'default_res_id': self.id
            }
        }

    def action_cancel_approval(self):
        self.ensure_one()
        if self.approval_state != 'pending':
            raise UserError(_("Hanya dokumen status Pending yang bisa dibatalkan."))

        if self.approval_request_id:
            self.approval_request_id.action_cancel()

        self.write({'approval_state': 'draft'})

    def action_open_approval_request(self):
        """Open the related approval request form view."""
        self.ensure_one()
        if not self.approval_request_id:
            raise UserError(_("Tidak ada approval request untuk dokumen ini."))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Approval Request'),
            'res_model': 'approval.request',
            'res_id': self.approval_request_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _approval_config_for_record(self):
        """Alias untuk _get_approval_config agar konsisten dengan naming."""
        return self._get_approval_config()

