# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class TrainingEvaluation(models.Model):
    _name = 'mgmtsystem.training.evaluation'
    _description = "Évaluation de l’efficacité des formations"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # Liens
    session_id = fields.Many2one(
        'mgmtsystem.training.session',
        string="Formation évaluée",
        required=True, tracking=True,
        help="Séance de formation réellement réalisée."
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string="Collaborateur",
        required=True, tracking=True,
    )
    date_eval = fields.Date(
        string="Date d’évaluation",
        default=fields.Date.context_today
    )

    # Avant / après (échelle 1–5)
    pre_level = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="Niveau AVANT",
        help="Niveau global avant la formation (1–5)."
    )
    post_level = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="Niveau APRÈS",
        help="Niveau global après la formation (1–5)."
    )

    # Kirkpatrick (1–4)
    reaction_score = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="L1 Réaction (à chaud)",
        help="Satisfaction immédiate (1–5)."
    )
    learning_score = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="L2 Apprentissage",
        help="Niveau d’apprentissage mesuré (1–5)."
    )
    behavior_score = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="L3 Comportement",
        help="Changement sur le poste après 3–6 mois (1–5)."
    )
    results_score = fields.Selection(
        [(str(i), str(i)) for i in range(1, 6)],
        string="L4 Résultats",
        help="Impact business mesuré (1–5)."
    )

    manager_feedback = fields.Text(string="Retour manager")
    employee_feedback = fields.Text(string="Retour collaborateur")

    # Calculs
    presence_rate = fields.Float(
        string="Taux de présence (%)",
        help="Repris de la session si disponible."
    )
    effectiveness_score = fields.Float(
        string="Score global d’efficacité /100",
        compute="_compute_effectiveness", store=False
    )

    state = fields.Selection(
        [('draft', 'Brouillon'), ('done', 'Terminé')],
        default='draft', tracking=True
    )

    _sql_constraints = [
        ('unique_employee_session',
         'unique(session_id, employee_id)',
         'Une seule évaluation par collaborateur et par session est autorisée.')
    ]

    # ---------------------------------------------------------------------
    # COMPUTES
    # ---------------------------------------------------------------------
    @api.depends('reaction_score', 'learning_score', 'behavior_score', 'results_score')
    def _compute_effectiveness(self):
        for rec in self:
            vals = []
            for f in ('reaction_score', 'learning_score', 'behavior_score', 'results_score'):
                v = getattr(rec, f)
                if v:
                    vals.append(int(v))
            rec.effectiveness_score = (sum(vals) / len(vals) * 20.0) if vals else 0.0

    # ---------------------------------------------------------------------
    # ACTIONS
    # ---------------------------------------------------------------------
    def action_mark_done(self):
        """Passe l’évaluation à 'Terminé' et met à jour la fiche de compétences du collaborateur
        sur les compétences ciblées par la formation (si disponibles sur la session/plan)."""
        Comp = self.env['mgmtsystem.competency']
        Profile = self.env['mgmtsystem.competency.profile']
        ProfileLine = self.env['mgmtsystem.competency.profile.skill']

        for rec in self:
            # Récupérer compétences visées via la session -> plan (si présent)
            skills = Comp
            if rec.session_id and getattr(rec.session_id, 'plan_id', False) and rec.session_id.plan_id.competency_ids:
                skills = rec.session_id.plan_id.competency_ids

            # Mettre à jour/ créer la fiche du collaborateur
            profile = Profile.search([('employee_id', '=', rec.employee_id.id)], limit=1)
            if not profile:
                profile = Profile.create({
                    'employee_id': rec.employee_id.id,
                    'note': _("Créé automatiquement depuis une évaluation de formation."),
                })

            # Si un niveau post formation est saisi, on l’applique aux compétences visées
            if rec.post_level and skills:
                post_level_int = int(rec.post_level)
                for skill in skills:
                    line = ProfileLine.search([
                        ('profile_id', '=', profile.id),
                        ('skill_id', '=', skill.id),
                    ], limit=1)
                    if line:
                        if (line.current_level or 0) < post_level_int:
                            line.current_level = post_level_int
                    else:
                        ProfileLine.create({
                            'profile_id': profile.id,
                            'skill_id': skill.id,
                            'current_level': post_level_int,
                        })

            rec.state = 'done'
        return True
