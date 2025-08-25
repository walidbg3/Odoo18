# -*- coding: utf-8 -*-
from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class CompetencyDashboard(models.TransientModel):
    _name = 'mgmtsystem.competency.dashboard'
    _description = 'Tableau de bord Compétences / Formations'
    _inherit = ['mail.thread']  # pour avoir un minimum d’audit si besoin (facultatif)

    # -- Période d’analyse
    date_from = fields.Date(string="Du", default=lambda self: date.today().replace(month=1, day=1))
    date_to = fields.Date(string="Au", default=lambda self: date.today())

    # -- KPIs (calculés)
    total_employees = fields.Integer(string="Effectif total", compute='_compute_metrics')
    trained_employees = fields.Integer(string="Personnel formé", compute='_compute_metrics')
    trained_ratio = fields.Float(string="% formé", compute='_compute_metrics')

    plans_planned = fields.Integer(string="Formations prévues", compute='_compute_metrics')
    plans_done = fields.Integer(string="Formations réalisées", compute='_compute_metrics')
    plans_cancelled = fields.Integer(string="Formations annulées", compute='_compute_metrics')

    budget_planned_total = fields.Float(string="Budget prévu", compute='_compute_metrics')
    budget_done_total = fields.Float(string="Budget consommé", compute='_compute_metrics')
    budget_gap = fields.Float(string="Écart budget", compute='_compute_metrics')

    satisfaction_avg = fields.Float(string="Taux de satisfaction (moy. L1)", compute='_compute_metrics')

    gaps_count = fields.Integer(string="Écarts de compétences", compute='_compute_metrics')
    expiring_certs_count = fields.Integer(string="Certifs en fin de validité (30 j)", compute='_compute_metrics')

    # -------------------------------------------------------------------------
    # Compute global
    # -------------------------------------------------------------------------
    @api.depends('date_from', 'date_to')
    def _compute_metrics(self):
        Employee = self.env['hr.employee']
        Plan = self.env['mgmtsystem.training.plan']
        Session = self.env['mgmtsystem.training.session']
        Eval = self.env['mgmtsystem.training.evaluation']
        SkillLine = self.env['mgmtsystem.competency.profile.skill']
        Cert = self.env['mgmtsystem.competency.profile.cert']

        for rec in self:
            df, dt = rec.date_from, rec.date_to
            # -- Effectif
            rec.total_employees = Employee.search_count([('active', '=', True)])

            # -- Employés formés (participants à une session réalisée dans la période)
            dom_sess = []
            if df:
                dom_sess.append(('date_done', '>=', df))
            if dt:
                dom_sess.append(('date_done', '<=', dt))
            sessions = Session.search(dom_sess)
            emp_ids = set()
            for s in sessions:
                for emp in getattr(s, 'participant_ids', self.env['hr.employee']):
                    emp_ids.add(emp.id)
            rec.trained_employees = len(emp_ids)
            rec.trained_ratio = (rec.trained_employees / rec.total_employees * 100.0) if rec.total_employees else 0.0

            # -- Plans formations
            dom_plan = []
            if df:
                dom_plan.append(('planned_date', '>=', df))
            if dt:
                dom_plan.append(('planned_date', '<=', dt))
            plans = Plan.search(dom_plan)
            rec.plans_planned = len(plans.filtered(lambda p: p.state == 'planned'))
            rec.plans_done = len(plans.filtered(lambda p: p.state == 'done'))
            rec.plans_cancelled = len(plans.filtered(lambda p: p.state == 'cancelled'))

            # -- Budgets
            rec.budget_planned_total = sum(plans.mapped('budget_amount') or [0.0])
            rec.budget_done_total = sum(plans.filtered(lambda p: p.state == 'done').mapped('budget_amount') or [0.0])
            rec.budget_gap = rec.budget_planned_total - rec.budget_done_total

            # -- Satisfaction (L1) = moyenne reaction_score (1..5) * 20 => %
            dom_eval = []
            if df:
                dom_eval.append(('date_eval', '>=', df))
            if dt:
                dom_eval.append(('date_eval', '<=', dt))
            evals = Eval.search(dom_eval)
            vals = []
            for e in evals:
                if e.reaction_score:
                    try:
                        vals.append(int(e.reaction_score))
                    except Exception:
                        pass
            rec.satisfaction_avg = (sum(vals) / len(vals) * 20.0) if vals else 0.0

            # -- Écarts de compétences (lignes où gap = True)
            rec.gaps_count = SkillLine.search_count([('gap', '=', True)])

            # -- Certifs qui expirent <= 30 jours
            in_30 = date.today() + relativedelta(days=30)
            rec.expiring_certs_count = Cert.search_count([
                '|',
                ('is_expiring', '=', True),
                '&', ('valid_until', '!=', False), ('valid_until', '<=', in_30),
            ])

    # -------------------------------------------------------------------------
    # Boutons d’ouverture (actions)
    # -------------------------------------------------------------------------
    def _default_dates_context(self):
        ctx = {}
        if self.date_from:
            ctx['search_default_date_from'] = self.date_from.isoformat()
        if self.date_to:
            ctx['search_default_date_to'] = self.date_to.isoformat()
        return ctx

    def action_open_plans(self):
        """Ouvre les plans (list/graph) filtrés sur la période."""
        self.ensure_one()
        domain = []
        if self.date_from:
            domain.append(('planned_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('planned_date', '<=', self.date_to))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Plans de formation'),
            'res_model': 'mgmtsystem.training.plan',
            'view_mode': 'list,graph,form',
            'domain': domain,
            'target': 'current',
            'context': {},
        }

    def action_open_sessions(self):
        """Sessions réalisées dans la période."""
        self.ensure_one()
        domain = []
        if self.date_from:
            domain.append(('date_done', '>=', self.date_from))
        if self.date_to:
            domain.append(('date_done', '<=', self.date_to))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Formations réalisées'),
            'res_model': 'mgmtsystem.training.session',
            'view_mode': 'list,form',
            'domain': domain,
            'target': 'current',
        }

    def action_open_evaluations(self):
        """Évaluations sur la période (utile pour satisfaction)."""
        self.ensure_one()
        domain = []
        if self.date_from:
            domain.append(('date_eval', '>=', self.date_from))
        if self.date_to:
            domain.append(('date_eval', '<=', self.date_to))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Évaluations'),
            'res_model': 'mgmtsystem.training.evaluation',
            'view_mode': 'list,form',
            'domain': domain,
            'target': 'current',
        }

    def action_open_gaps(self):
        """Cartographie des écarts: ouvre les lignes de profil avec gap."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Écarts de compétences'),
            'res_model': 'mgmtsystem.competency.profile.skill',
            'view_mode': 'list,graph,pivot,form',
            'domain': [('gap', '=', True)],
            'target': 'current',
        }

    def action_open_expiring_certs(self):
        """Certifications expirant sous 30 jours."""
        self.ensure_one()
        in_30 = date.today() + relativedelta(days=30)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Certifications à échéance'),
            'res_model': 'mgmtsystem.competency.profile.cert',
            'view_mode': 'list,form',
            'domain': ['|', ('is_expiring', '=', True), '&', ('valid_until', '!=', False), ('valid_until', '<=', in_30)],
            'target': 'current',
        }
