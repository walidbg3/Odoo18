from odoo import models, fields, api
from datetime import date

class ManagementSystemRiskAction(models.Model):
    _name = 'mgmtsystem.risk.action'
    _description = 'Plan d’Action Risque'

    # dans class MgmtsystemRiskAction(models.Model):
    _rec_name = 'action_ref'

    action_ref = fields.Char(
        string='N° Action',
        required=True, readonly=True, copy=False, index=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.risk.action')
    )

    risk_ref = fields.Char(related='risk_id.risk_ref', string='ID Risque', readonly=True, store=False)



    name = fields.Char(required=True)
    action_type = fields.Selection([
        ('immediate', 'Immédite'),
        ('corrective', 'Corrective'),
        ('preventive', 'Préventive')
    ], string='Type d’Action')
    risk_id = fields.Many2one('mgmtsystem.risk', string='Risque', required=True, ondelete='cascade')
    responsible_id = fields.Many2one('res.users', string='Responsable')
    start_date = fields.Date(string='Date de début')
    due_date = fields.Date(string='Date d’échéance')
    status = fields.Selection([
        ('draft', 'Brouillon'),
        ('in_progress', 'En cours'),
        ('done', 'Terminé'),
        ('cancelled', 'Annulé')
    ], default='draft', string='Statut')
    priority = fields.Selection([
        ('low', 'Basse'),
        ('medium', 'Moyenne'),
        ('high', 'Haute')
    ], string='Priorité')
    progress = fields.Float(string="Avancement (%)", digits=(3,1))
    attachment_ids = fields.Many2many('ir.attachment', string='Pièces Jointes')

    is_overdue = fields.Boolean(compute='_compute_is_overdue', store=True)

    @api.depends('due_date', 'status')
    def _compute_is_overdue(self):
        today = date.today()
        for rec in self:
            rec.is_overdue = bool(rec.due_date and rec.status != 'done' and rec.due_date < today)

