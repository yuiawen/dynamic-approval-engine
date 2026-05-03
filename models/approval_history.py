from odoo import models, fields

class ApprovalHistory(models.Model):
    _name = 'approval.history'
    _description = 'Approval Audit Trail'
    _order = 'create_date desc'

    request_id = fields.Many2one('approval.request', string='Request', ondelete='cascade')
    user_id = fields.Many2one('res.users', string='User')
    timestamp = fields.Datetime(default=fields.Datetime.now)
    action = fields.Selection([
        ('submit', 'Submitted'),
        ('approve', 'Approved'),
        ('reject', 'Rejected')
    ], string='Action')
    notes = fields.Text(string='Notes/Reason')
    role_at_approval = fields.Char(string='Role at Approval')