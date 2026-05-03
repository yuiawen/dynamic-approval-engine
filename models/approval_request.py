from odoo import models, fields, api, _
from odoo.exceptions import UserError, AccessError, ValidationError


class ApprovalRequest(models.Model):
    _name = 'approval.request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Approval Transaction'
    _order = 'create_date desc'
    _rec_name = 'name'

    name = fields.Char(string='Reference', compute='_compute_name', store=True)
    res_model = fields.Char(string='Related Model', required=True)
    res_id = fields.Integer(string='Related ID', required=True)
    model_label = fields.Char(string='Jenis Dokumen', compute='_compute_model_label', store=True)

    # Mapping model name to user-friendly label
    MODEL_LABELS = {
        'leave.request': 'Pengajuan Cuti',
        'reimbursement.request': 'Pengajuan Reimbursement',
        'purchase.order': 'Purchase Order',
        'crm.bank.guarantee': 'Bank Guarantee',
    }

    @api.depends('res_model')
    def _compute_model_label(self):
        for rec in self:
            if rec.res_model:
                label = self.MODEL_LABELS.get(rec.res_model, "")
                if not label:
                    try:
                        ir_model = rec.env['ir.model'].sudo().search([('model', '=', rec.res_model)], limit=1)
                        if ir_model:
                            label = ir_model.name
                        else:
                            label = rec.res_model.replace('.', ' ').title()
                    except Exception:
                        label = rec.res_model.replace('.', ' ').title()
                rec.model_label = label
            else:
                rec.model_label = ""

    @api.depends('res_model', 'res_id', 'create_date')
    def _compute_name(self):
        for rec in self:
            record_name = ""
            model_label = ""
            
            # Get user-friendly model label
            if rec.res_model:
                model_label = self.MODEL_LABELS.get(rec.res_model, "")
                if not model_label:
                    # Try to get from ir.model description
                    try:
                        ir_model = rec.env['ir.model'].sudo().search([('model', '=', rec.res_model)], limit=1)
                        if ir_model:
                            model_label = ir_model.name
                        else:
                            model_label = rec.res_model.replace('.', ' ').title()
                    except Exception:
                        model_label = rec.res_model.replace('.', ' ').title()
            
            # Try to get the name/reference from the original record
            if rec.res_model and rec.res_id:
                try:
                    original_record = rec.env[rec.res_model].sudo().browse(rec.res_id)
                    if original_record.exists():
                        record_name = original_record.display_name or ""
                except Exception:
                    record_name = ""
            
            if rec.id:
                if record_name and model_label:
                    rec.name = f"APR-{rec.id}: {model_label} - {record_name}"
                elif model_label:
                    rec.name = f"APR-{rec.id}: {model_label} #{rec.res_id}"
                else:
                    rec.name = f"APR-{rec.id}: {rec.res_model} #{rec.res_id}"
            else:
                if model_label:
                    rec.name = f"APR-New: {model_label}"
                else:
                    rec.name = f"APR-New: {rec.res_model}"

    request_date = fields.Datetime(default=fields.Datetime.now, tracking=True)
    requester_id = fields.Many2one('res.users', string='Requester', required=True, tracking=True)

    approval_config_id = fields.Many2one('approval.config', string='Configuration Used', tracking=True)

    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
            ('cancel', 'Cancelled'),
        ],
        default='pending',
        tracking=True,
    )

    current_step = fields.Integer(default=1, string='Current Level', tracking=True)
    history_ids = fields.One2many('approval.history', 'request_id', string='History')

    waiting_approver_ids = fields.Many2many(
        'res.users',
        'approval_request_waiting_approver_rel',
        'request_id',
        'user_id',
        string='Waiting Approvers',
        compute='_compute_waiting_approvers',
        store=True,
        readonly=True,
    )
    waiting_approver_id = fields.Many2one(
        'res.users',
        string='Waiting Approver',
        compute='_compute_waiting_approvers',
        store=True,
        readonly=True,
        index=True,
    )
    is_waiting_approver = fields.Boolean(
        string='Is Waiting Approver',
        compute='_compute_is_waiting_approver',
        readonly=True,
    )

    # ---------------------------------------------------------------------
    # CREATE / WRITE GUARDS (anti bypass via RPC)
    # ---------------------------------------------------------------------

    def _is_manager(self):
        return self.env.user.has_group('dynamic_approval_engine.group_approval_manager')

    def _ctx_engine_create(self):
        return bool(self.env.context.get('approval_engine_create'))

    def _ctx_engine_write(self):
        return bool(self.env.context.get('approval_engine_write'))

    def _validate_source_and_config(self, vals):
        """Validasi source record + config agar request tidak bisa dibuat untuk record arbitrary."""
        res_model = vals.get('res_model')
        res_id = vals.get('res_id')
        if not res_model or not res_id:
            raise ValidationError(_("res_model dan res_id wajib diisi."))

        try:
            source = self.env[res_model].browse(res_id)
        except Exception:
            raise UserError(_("Model '%s' tidak valid.") % res_model)

        if not source.exists():
            raise UserError(_("Dokumen sumber tidak ditemukan (%s #%s).") % (res_model, res_id))

        # pastikan user punya akses baca ke dokumen sumber
        source.check_access_rights('read')
        source.check_access_rule('read')

        cfg_id = vals.get('approval_config_id')
        if not cfg_id:
            cfg = self.env['approval.config'].find_for_record(source)
            if not cfg:
                raise UserError(_("Tidak ditemukan approval.config yang cocok untuk dokumen ini."))
            vals['approval_config_id'] = cfg.id
        else:
            cfg = self.env['approval.config'].browse(cfg_id)
            if not cfg.exists():
                raise UserError(_("approval.config tidak ditemukan."))
            if cfg.model_id.model != res_model:
                raise UserError(_("approval.config '%s' tidak sesuai model dokumen (%s).") % (cfg.display_name, res_model))
            domain = cfg._eval_domain_condition()
            if source.sudo().search_count([('id', '=', source.id)] + list(domain)) <= 0:
                raise UserError(_("Dokumen tidak memenuhi domain_condition approval.config '%s'.") % cfg.display_name)

        return source, cfg

    @api.model_create_multi
    def create(self, vals_list):
        is_manager = self._is_manager()
        engine_create = self._ctx_engine_create()

        for vals in vals_list:
            # Non-manager: hanya boleh create lewat tombol (context flag)
            if not is_manager and not engine_create:
                raise AccessError(_("Approval Request hanya boleh dibuat lewat tombol 'Request Approval'."))

            # requester_id dipaksa untuk non-manager
            if not is_manager:
                vals['requester_id'] = self.env.user.id

            # default minimal
            vals.setdefault('state', 'pending')
            vals.setdefault('current_step', 1)

            # validasi source + config
            self._validate_source_and_config(vals)

        return super().create(vals_list)

    def write(self, vals):
        # Manager bebas
        if self._is_manager():
            return super().write(vals)

        # Write dari engine (approve/reject/cancel) diizinkan
        if self._ctx_engine_write():
            return super().write(vals)

        # Allow write “mail followers” saja (aman untuk chatter)
        mail_only = {'message_follower_ids', 'message_partner_ids'}
        if set(vals.keys()).issubset(mail_only):
            return super().write(vals)

        # Non-manager: batasi ketat
        for rec in self:
            # requester hanya boleh cancel pending (opsional fallback; idealnya via action_cancel())
            if rec.requester_id.id == self.env.user.id:
                if set(vals.keys()) == {'state'} and vals.get('state') == 'cancel' and rec.state == 'pending':
                    return super(ApprovalRequest, rec.with_context(approval_engine_write=True)).write(vals)
                raise AccessError(_("Anda hanya boleh membatalkan request (Cancel). Perubahan lain tidak diizinkan."))

            # approver jangan bisa write via RPC (harus via process_approval_step)
            raise AccessError(_("Perubahan Approval Request hanya boleh melalui aksi Approve/Reject."))

        return False

    # ---------------------------------------------------------------------
    # Waiting approver(s)
    # ---------------------------------------------------------------------

    @api.depends('state', 'current_step', 'approval_config_id', 'requester_id')
    def _compute_waiting_approvers(self):
        import logging
        _logger = logging.getLogger(__name__)
        for req in self:
            approver = self.env['res.users']
            if req.state == 'pending' and req.approval_config_id:
                try:
                    approver = req.sudo().get_current_approver_user() or self.env['res.users']
                    _logger.info("Approval Request %s: waiting_approver = %s", req.id, approver.name if approver else 'None')
                except Exception as e:
                    _logger.error("Error computing waiting_approver for request %s: %s", req.id, str(e))
                    approver = self.env['res.users']

            req.waiting_approver_ids = [(6, 0, approver.ids)]
            req.waiting_approver_id = approver[:1].id if approver else False

    def _compute_is_waiting_approver(self):
        for req in self:
            req.is_waiting_approver = bool(req.waiting_approver_ids.filtered(lambda u: u.id == self.env.user.id))

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------

    def _get_source_record(self):
        self.ensure_one()
        return self.env[self.res_model].browse(self.res_id)

    def _message_post_source(self, body):
        self.ensure_one()
        source = self._get_source_record()
        if source.exists() and hasattr(source, 'message_post'):
            source.sudo().message_post(body=body, subtype_xmlid='mail.mt_comment')

    def _subscribe_users(self, users):
        self.ensure_one()
        partner_ids = []
        for u in users:
            if u and u.partner_id:
                partner_ids.append(u.partner_id.id)
        if partner_ids:
            self.message_subscribe(partner_ids=list(set(partner_ids)))

    def _schedule_todo_activity(self, user, summary, note):
        self.ensure_one()
        if not user:
            return
        activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if not activity_type:
            return
        self.activity_schedule(
            activity_type_id=activity_type.id,
            user_id=user.id,
            summary=summary,
            note=note,
        )

    def _close_todo_activities(self):
        """STRICT TRD-safe: tutup activity 'Approval Needed' (todo) setelah action selesai."""
        activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if not activity_type:
            return
        activities = self.env['mail.activity'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('activity_type_id', '=', activity_type.id),
        ])
        if activities:
            activities.action_feedback()

    def _get_employee_for_user(self, user):
        if not user:
            return self.env['hr.employee']
        return self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)

    def _snapshot_role(self, user):
        employee = self._get_employee_for_user(user)
        if employee and employee.job_id:
            return employee.job_id.name
        return user.name if user else ''

    # -------------------------------------------------------------------------
    # Core: Approver resolution
    # -------------------------------------------------------------------------

    def _get_requester_employee(self):
        self.ensure_one()
        employee = self.env['hr.employee'].search([('user_id', '=', self.requester_id.id)], limit=1)
        if not employee:
            raise UserError(_("Requester tidak terhubung dengan data Employee (HR)."))
        return employee

    def _get_approvers(self, line_config, requester_employee):
        self.ensure_one()

        if not line_config:
            return self.env['res.users']

        if line_config.approver_type == 'specific_user':
            return line_config.user_id

        if line_config.approver_type == 'hierarchy':
            target_emp = requester_employee
            for _level in range(line_config.hierarchy_level or 1):
                if not target_emp.parent_id:
                    raise UserError(_("Struktur Organisasi (Parent/Manager) terputus di %s") % target_emp.name)
                target_emp = target_emp.parent_id

            if not target_emp.user_id:
                raise UserError(_("Manager %s tidak memiliki User Login.") % target_emp.name)
            return target_emp.user_id

        if line_config.approver_type == 'job_position':
            domain = [('job_id', '=', line_config.job_id.id)]
            if requester_employee.company_id:
                domain.append(('company_id', 'in', [False, requester_employee.company_id.id]))

            employees = self.env['hr.employee'].search(domain, order='id asc')
            employees = employees.filtered(lambda e: e.user_id)
            if not employees:
                raise UserError(
                    _("Tidak ada Employee dengan job '%s' yang punya User Login.")
                    % (line_config.job_id.display_name,)
                )
            return employees[0].user_id

        return self.env['res.users']

    def get_current_approver_user(self):
        """Get approver for current step. Lines are ordered by sequence, step 1 = first line, etc."""
        self.ensure_one()
        if not self.approval_config_id:
            return False
        
        # Get all lines ordered by sequence
        lines = self.approval_config_id.approval_line_ids.sorted('sequence')
        if not lines:
            return False
        
        # current_step is 1-based index
        step_index = self.current_step - 1
        if step_index < 0 or step_index >= len(lines):
            return False
        
        current_line = lines[step_index]
        requester_employee = self._get_requester_employee()
        return self._get_approvers(current_line, requester_employee)

    def action_refresh_approver(self):
        """Manual refresh waiting approver - useful after employee hierarchy changes."""
        for req in self:
            if req.state == 'pending':
                req._compute_waiting_approvers()
                req._compute_name()
        return True

    # -------------------------------------------------------------------------
    # UI BUTTON HANDLERS (called from approval_request_views.xml)
    # -------------------------------------------------------------------------

    def action_approve(self):
        for req in self:
            if req.state != 'pending':
                continue
            req.process_approval_step(self.env.user, 'approve')
        return True

    def action_reject(self):
        """Legacy reject tanpa wizard (jangan dipakai untuk strict TRD)."""
        for req in self:
            if req.state != 'pending':
                continue
            req.process_approval_step(self.env.user, 'reject', notes=_('Rejected'))
        return True

    def action_reject_wizard(self):
        """STRICT TRD: Reject harus lewat wizard untuk input alasan."""
        self.ensure_one()
        return {
            'name': _('Reject Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'approval.rejection.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': 'approval.request',
                'active_id': self.id,
            }
        }

    # -------------------------------------------------------------------------
    # Core: State transitions
    # -------------------------------------------------------------------------

    def process_approval_step(self, user, action, notes=False):
        self.ensure_one()

        if action == 'approve':
            current_approver = self.get_current_approver_user()

            if (
                user == self.requester_id
                and not self.approval_config_id.allow_self_approve
                and not user.has_group('dynamic_approval_engine.group_approval_manager')
            ):
                raise UserError(_("Requester tidak boleh approve request miliknya sendiri."))

            if user != current_approver and not user.has_group('dynamic_approval_engine.group_approval_manager'):
                raise UserError(_("Anda bukan approver yang berwenang untuk tahap ini."))

        # STRICT TRD action values: submit/approve/reject
        self.env['approval.history'].create({
            'request_id': self.id,
            'user_id': user.id,
            'action': action,
            'notes': notes or (action == 'approve' and 'Approved') or '',
            'role_at_approval': self._snapshot_role(user),
        })

        actor = user.display_name

        if action == 'reject':
            self.with_context(approval_engine_write=True).write({'state': 'rejected'})
            body = _("<b>Rejected</b> by %s<br/>Reason: %s") % (actor, (notes or '-'))
            self.message_post(body=body, subtype_xmlid='mail.mt_comment')
            self._message_post_source(body)
            self._close_todo_activities()
            return False

        if action == 'approve':
            # Get all lines sorted by sequence, then find next by index
            lines = self.approval_config_id.approval_line_ids.sorted('sequence')
            next_step = self.current_step + 1
            next_step_index = next_step - 1  # 0-based index
            
            if next_step_index < len(lines):
                next_line = lines[next_step_index]
                self.with_context(approval_engine_write=True).write({'current_step': next_step})

                requester_employee = self._get_requester_employee()
                next_approver = self._get_approvers(next_line, requester_employee)

                self._subscribe_users([self.requester_id, next_approver])
                body = _("<b>Approved</b> by %s. Moved to step %s. Next approver: %s") % (
                    actor,
                    next_step,
                    (next_approver.display_name if next_approver else '-'),
                )
                self.message_post(body=body, subtype_xmlid='mail.mt_comment')
                self._message_post_source(body)

                self._close_todo_activities()

                if next_approver:
                    self._schedule_todo_activity(
                        next_approver,
                        summary=_('Approval Needed'),
                        note=_('Please approve step %s for %s (%s #%s).')
                        % (next_step, self.display_name, self.res_model, self.res_id),
                    )
                return False

            self.with_context(approval_engine_write=True).write({'state': 'approved'})
            body = _("<b>Approved</b> by %s. All steps completed.") % actor
            self.message_post(body=body, subtype_xmlid='mail.mt_comment')
            self._message_post_source(body)

            self._close_todo_activities()

            # STRICT TRD: final callback wajib valid
            self._execute_final_callback()
            return True

        raise UserError(_("Unknown approval action: %s") % action)

    def _execute_final_callback(self):
        self.ensure_one()
        method_name = (self.approval_config_id.final_method_to_call or '').strip()
        if not method_name:
            raise UserError(_("final_method_to_call wajib diisi pada approval.config."))

        source_record = self._get_source_record()

        if source_record.exists() and hasattr(source_record, method_name):
            getattr(source_record.sudo(), method_name)()
        else:
            raise UserError(_("Method '%s' tidak ditemukan pada model %s") % (method_name, self.res_model))

    def action_cancel(self):
        for rec in self:
            if rec.state == 'approved':
                raise UserError(_("Tidak bisa membatalkan request yang sudah Approved."))

            rec.with_context(approval_engine_write=True).write({'state': 'cancel'})

            # STRICT TRD: history.action tidak ada 'cancel' -> pakai 'reject' + notes cancel
            rec.env['approval.history'].create({
                'request_id': rec.id,
                'user_id': rec.env.user.id,
                'action': 'reject',
                'notes': 'Cancelled by User',
                'role_at_approval': rec._snapshot_role(rec.env.user),
            })

            body = _("<b>Cancelled</b> by %s") % rec.env.user.display_name
            rec.message_post(body=body, subtype_xmlid='mail.mt_comment')
            rec._message_post_source(body)

            rec._close_todo_activities()
