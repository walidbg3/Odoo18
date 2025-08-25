from odoo import models, fields, api
from datetime import date

class ManagementSystemRisk(models.Model):
    _name = 'mgmtsystem.risk'
    _description = 'Risque'
    # dans class ManagementSystemRisk(models.Model):
    _rec_name = 'risk_ref'

    risk_ref = fields.Char(
        string='N° Risque',
        required=True, readonly=True, copy=False, index=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.risk')
    )

    name = fields.Char(required=True)
    description = fields.Text()
    risk_type = fields.Selection([
        ('strategic', 'Stratégique'),
        ('operational', 'Opérationnel'),
        ('financial', 'Financier'),
        ('compliance', 'Conformité')
    ], string='Type de Risque')
    responsible_id = fields.Many2one('res.users', string='Responsable')
    identification_date = fields.Date(string='Date d’identification')

    # Ton champ site en Selection
    site_id = fields.Selection([
        ('siege', 'Siège'),
        ('schiele_agadir', 'Schiele Agadir'),
        ('schiele_fes', 'Schiele Fès'),
        ('schiele_marrakech', 'Schiele Marrakech'),
        ('schiele_tanger', 'Schiele Tanger'),
    ], string='Site')

    process_id = fields.Many2one('mgmtsystem.system', string='Processus', help="Adapter si autre modèle de processus")
    activity_id = fields.Char(string='Activité')  # à remplacer par M2o si tu as un modèle

    evaluation_ids = fields.One2many('mgmtsystem.risk.evaluation', 'risk_id', string='Évaluations')
    action_ids = fields.One2many('mgmtsystem.risk.action', 'risk_id', string='Plans d’Actions')
    reevaluation_ids = fields.One2many('mgmtsystem.risk.reevaluation', 'risk_id', string='Réévaluations')
    regulatory_ids = fields.One2many('mgmtsystem.risk.regulatory', 'risk_id', string='Conformité réglementaire')



    # --- KPI Criticité (à partir de la dernière évaluation) ---
    last_severity = fields.Integer(string='Dernière Gravité', compute='_compute_last_scores', store=True)
    last_frequency = fields.Integer(string='Dernière Fréquence', compute='_compute_last_scores', store=True)
    criticality = fields.Integer(string='Criticité', compute='_compute_last_scores', store=True)

    criticality_level = fields.Selection([
        ('low', 'Faible'),
        ('medium', 'Moyenne'),
        ('high', 'Élevée'),
    ], string='Niveau de criticité', compute='_compute_last_scores', store=True)

    has_overdue_actions = fields.Boolean(
        string='Actions en retard',
        compute='_compute_has_overdue_actions',
        store=True
    )

    # --- Affichage et recherche: "[CODE] Nom" partout (dropdowns, M2O, etc.) ---
    def name_get(self):
        """Affiche les risques sous la forme: [risk_ref] name"""
        res = []
        for rec in self:
            code = rec.risk_ref or ''
            name = rec.name or ''
            display = f"[{code}] {name}" if code else name
            res.append((rec.id, display))
        return res

    @api.model
    def name_search(self, name, args=None, operator='ilike', limit=100):
        """Permet de rechercher par code OU par nom (ex: taper 'RSK' fonctionne)."""
        args = list(args or [])
        if name:
            domain = ['|', ('risk_ref', operator, name), ('name', operator, name)]
            recs = self.search(domain + args, limit=limit)
        else:
            recs = self.search(args, limit=limit)
        return recs.name_get()


    @api.depends('action_ids.is_overdue', 'action_ids.due_date', 'action_ids.status')
    def _compute_has_overdue_actions(self):
        """Marque le risque comme 'en retard' si au moins une action liée est en retard."""
        for r in self:
            r.has_overdue_actions = any(a.is_overdue for a in r.action_ids)

    # --- KPI Réévaluation respectée (proxy) ---
    reevaluation_respected = fields.Boolean(string='Réévaluation respectée', compute='_compute_reevaluation_respected', store=True)

    @api.depends('evaluation_ids.evaluation_date', 'evaluation_ids.severity', 'evaluation_ids.frequency')
    def _compute_last_scores(self):
        for rec in self:
            # prendre la dernière évaluation par date
            last = False
            if rec.evaluation_ids:
                last = rec.evaluation_ids.sorted(lambda e: (e.evaluation_date or date.min))[-1]
            sev = last.severity if last else 0
            freq = last.frequency if last else 0
            crit = (sev or 0) * (freq or 0)

            rec.last_severity = sev
            rec.last_frequency = freq
            rec.criticality = crit
            # bornes (à adapter)
            if crit >= 15:
                level = 'high'
            elif crit >= 6:
                level = 'medium'
            else:
                level = 'low'
            rec.criticality_level = level

    @api.depends('reevaluation_ids.reevaluation_date', 'reevaluation_ids.next_review_date')
    def _compute_reevaluation_respected(self):
        for rec in self:
            # On considère la dernière réévaluation
            ok = False
            if rec.reevaluation_ids:
                last = rec.reevaluation_ids.sorted(lambda r: (r.reevaluation_date or date.min))[-1]
                if last.next_review_date and last.reevaluation_date:
                    ok = last.reevaluation_date <= last.next_review_date
            rec.reevaluation_respected = ok

