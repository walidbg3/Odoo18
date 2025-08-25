from odoo import models, fields

class ManagementSystemRiskEvaluation(models.Model):
    _name = 'mgmtsystem.risk.evaluation'
    _description = 'Évaluation de Risque'
    
    _rec_name = 'evaluation_ref'

    evaluation_ref = fields.Char(
        string='N° Évaluation',
        required=True, readonly=True, copy=False, index=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.risk.evaluation')
    )

    risk_id = fields.Many2one('mgmtsystem.risk', string='Risque', required=True, ondelete='cascade')
    risk_ref = fields.Char(related='risk_id.risk_ref', string='ID Risque', readonly=True, store=False)
    # ➕ NOUVEAU : date d’évaluation
    evaluation_date = fields.Date(string="Date d’évaluation", default=fields.Date.context_today)

    severity = fields.Integer(string='Gravité')
    frequency = fields.Integer(string='Fréquence')
    control = fields.Char(string='Mesures de Contrôle')
    detectability = fields.Integer(string='Détectabilité')
    methodology = fields.Char(string='Méthodologie')
    evaluator_comments = fields.Text(string='Commentaires')

    # ➕ NOUVEAU : ID du risque (affichage)
    risk_ref = fields.Integer(string="ID Risque", related='risk_id.id', store=False, readonly=True)

