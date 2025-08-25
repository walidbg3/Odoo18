from odoo import models, fields

class ManagementSystemRiskReevaluation(models.Model):
    _name = 'mgmtsystem.risk.reevaluation'
    _description = 'Réévaluation de Risque'

    risk_id = fields.Many2one('mgmtsystem.risk', string='Risque', required=True, ondelete='cascade') 
    # dans class MgmtsystemRiskReevaluation(models.Model):
    _rec_name = 'reevaluation_ref'

    reevaluation_ref = fields.Char(
        string='N° Réévaluation',
        required=True, readonly=True, copy=False, index=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.risk.reevaluation')
    )

    risk_ref = fields.Char(related='risk_id.risk_ref', string='ID Risque', readonly=True, store=False)


    reevaluation_date = fields.Date(string='Date de Réévaluation')
    new_severity = fields.Integer(string='Nouvelle Gravité')
    new_frequency = fields.Integer(string='Nouvelle Fréquence')
    new_control = fields.Char(string='Nouvelles Mesures')
    decision = fields.Selection([
        ('maintain', 'Maintenir'),
        ('reduce', 'Réduire'),
        ('eliminate', 'Éliminer')
    ], string='Décision')
    next_review_date = fields.Date(string='Prochaine Revue')
    risk_ref = fields.Integer(string="ID Risque", related='risk_id.id', store=False, readonly=True)

