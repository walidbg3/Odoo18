# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class TrainingSession(models.Model):
    _name = 'mgmtsystem.training.session'
    _description = 'Training Session'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Libellé", required=True, tracking=True)
    plan_id = fields.Many2one(
        'mgmtsystem.training.plan', string="Formation réalisée (plan)",
        required=True, ondelete='restrict', tracking=True
    )
    date_done = fields.Date(string="Date de réalisation", required=True, tracking=True)

    # Compétences visées = celles du plan (lecture seule ici)
    competency_ids = fields.Many2many(
        related='plan_id.competency_ids', string="Compétences visées", readonly=True
    )

    participant_line_ids = fields.One2many(
        'mgmtsystem.training.session.participant', 'session_id', string="Participants"
    )

    presence_rate = fields.Float(
        string="Taux de présence (%)", digits=(16, 2),
        compute='_compute_presence_rate'
    )

    # Attestations globales de la session (en plus des attestations par participant)
    attestation_ids = fields.Many2many(
        'ir.attachment', 'mgmtsys_training_session_att_rel',
        'session_id', 'attachment_id',
        string="Attestations (session)"
    )

    state = fields.Selection(
        [('draft', 'Brouillon'), ('done', 'Réalisée')],
        default='draft', tracking=True
    )

    @api.depends('participant_line_ids.present')
    def _compute_presence_rate(self):
        for rec in self:
            total = len(rec.participant_line_ids)
            present = sum(1 for l in rec.participant_line_ids if l.present)
            rec.presence_rate = (present * 100.0 / total) if total else 0.0

    def action_mark_done(self):
        """Passe en 'Réalisée' et met à jour les compétences sur les fiches collaborateurs."""
        for rec in self:
            rec.write({'state': 'done'})
            rec._apply_competencies_to_profiles()
        return True

    def action_print_participation_report(self):
        self.ensure_one()
        return self.env.ref(
            'mgmtsystem_competency.action_report_training_session'
        ).report_action(self)

    # --- MAJ des compétences sur la fiche collaborateur -----------------------
    def _apply_competencies_to_profiles(self):
        """Pour chaque participant présent :
           - crée la fiche de compétences si absente,
           - aligne/améliore le niveau courant pour les compétences du plan.
        """
        Profile = self.env['mgmtsystem.competency.profile']
        ProfileSkill = self.env['mgmtsystem.competency.profile.skill']

        for line in self.participant_line_ids:
            if not line.present or not line.employee_id:
                continue

            emp = line.employee_id
            profile = Profile.search([('employee_id', '=', emp.id)], limit=1)
            if not profile:
                profile = Profile.create({
                    'employee_id': emp.id,
                    'job_id': emp.job_id.id if emp.job_id else False,
                    'department_id': emp.department_id.id if emp.department_id else False,
                })

            for comp in self.plan_id.competency_ids:
                ps = profile.profile_skill_ids.filtered(lambda s: s.skill_id.id == comp.id)[:1]
                if ps:
                    # Stratégie simple : porter current_level au required_level si inférieur,
                    # sinon +1 (sans dépasser 5).
                    new_lvl = ps.current_level or 0
                    if ps.required_level and new_lvl < ps.required_level:
                        new_lvl = ps.required_level
                    elif new_lvl < 5:
                        new_lvl += 1
                    ps.write({'current_level': new_lvl})
                else:
                    ProfileSkill.create({
                        'profile_id': profile.id,
                        'skill_id': comp.id,
                        'required_level': 0,
                        'current_level': 1,
                    })


class TrainingSessionParticipant(models.Model):
    _name = 'mgmtsystem.training.session.participant'
    _description = 'Training Session Participant'

    session_id = fields.Many2one(
        'mgmtsystem.training.session', string="Session",
        required=True, ondelete='cascade'
    )
    employee_id = fields.Many2one('hr.employee', string="Employé", required=True)
    present = fields.Boolean(string="Présent", default=True)
    evaluation = fields.Selection(
        [('1','1'), ('2','2'), ('3','3'), ('4','4'), ('5','5')],
        string="Évaluation (1–5)"
    )
    certificate_ids = fields.Many2many(
        'ir.attachment', 'mgmtsys_training_cert_att_rel',
        'line_id', 'attachment_id',
        string="Attestations (participant)"
    )
    note = fields.Char(string="Note")

    _sql_constraints = [
        ('unique_participant',
         'unique(session_id, employee_id)',
         'Cet employé est déjà ajouté à cette session.')
    ]
