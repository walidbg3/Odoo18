from odoo import models, fields, api

class MgmtsystemRiskRegulatory(models.Model):
    _name = 'mgmtsystem.risk.regulatory'
    _description = 'Conformité réglementaire liée à un risque'

    risk_id = fields.Many2one(
        'mgmtsystem.risk',
        string='Risque concerné',
        required=True,
        ondelete='cascade'
    )
    
    # dans class MgmtsystemRiskRegulatory(models.Model):
    _rec_name = 'regulatory_ref'

    regulatory_ref = fields.Char(
        string='N° Conformité',
        required=True, readonly=True, copy=False, index=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.risk.regulatory')
    )

    risk_ref = fields.Char(related='risk_id.risk_ref', string='ID Risque', readonly=True, store=False)


    reference = fields.Char(
        string='Référence réglementaire',
        help='Code, norme ou lien réglementaire'
    )

    compliance_state = fields.Selection([
        ('compliant', 'Conforme'),
        ('non_compliant', 'Non Conforme'),
        ('pending', 'En attente'),
    ], string='État de conformité', default='pending')

    # Champ à calculer automatiquement
    last_check_date = fields.Date(
        string='Date de dernière vérification',
        compute='_compute_last_check_date',
        store=False,
        readonly=True,
    )

    comment = fields.Text(string='Commentaire / Preuve de conformité')

    attachment_ids = fields.Many2many(
        'ir.attachment',
        'risk_regulatory_attachment_rel',
        'regulatory_id', 'attachment_id',
        string='Pièces jointes'
    )

    @api.depends('risk_id', 'risk_id.name')
    def _compute_last_check_date(self):
        """Dernière date d'identification parmi tous les risques ayant le même nom."""
        Risk = self.env['mgmtsystem.risk']
        for rec in self:
            rec.last_check_date = False
            name = rec.risk_id.name if rec.risk_id else False
            if not name:
                continue
            # Récupère toutes les dates d'identification pour ce nom de risque
            dates = Risk.search_read(
                [('name', '=', name), ('identification_date', '!=', False)],
                ['identification_date']
            )
            dates = [d['identification_date'] for d in dates if d.get('identification_date')]
            rec.last_check_date = max(dates) if dates else False
