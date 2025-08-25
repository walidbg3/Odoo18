# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class TrainingPlan(models.Model):
    _name = 'mgmtsystem.training.plan'
    _description = 'Training Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # -------------------------------------------------------------------------
    # CORE
    # -------------------------------------------------------------------------
    name = fields.Char(string="Intitulé de la formation", required=True, tracking=True)
    objective = fields.Text(string="Objectif de la formation")

    # Compétences visées
    competency_ids = fields.Many2many(
        'mgmtsystem.competency',
        'mgmtsystem_training_plan_competency_rel',
        'plan_id', 'competency_id',
        string="Compétences visées",
    )

    # Participants (employés) = USERS
    target_user_ids = fields.Many2many(
        'res.users',
        'mgmtsys_training_plan_user_rel',
        'plan_id', 'user_id',
        string="Participants (employés)",
        help="Sélectionnez ici les utilisateurs (internes) participants.",
    )

    # (Optionnel) Profils de compétences: résolus en users via employee_id.user_id
    target_profile_ids = fields.Many2many(
        'mgmtsystem.competency.profile',
        'mgmtsys_training_plan_profile_rel',
        'plan_id', 'profile_id',
        string="Participants (profils)",
        help="Profils de compétences (l’employé rattaché doit avoir un utilisateur).",
    )

    # Formateur
    trainer_type = fields.Selection(
        [('internal', 'Interne'), ('external', 'Externe')],
        string="Type de formateur",
        default='internal', required=True
    )
    trainer_id = fields.Many2one('hr.employee', string="Formateur interne")
    trainer_external_name = fields.Char(string="Formateur externe")

    # Planification
    planned_date = fields.Date(string="Date prévue")
    duration = fields.Float(string="Durée")
    duration_unit = fields.Selection(
        [('hours', 'Heures'), ('days', 'Jours')],
        string="Unité de durée",
        default='hours'
    )

    # Lieu / Modalité
    location_type = fields.Selection(
        [('onsite', 'Présentiel'), ('elearning', 'E-learning'), ('hybrid', 'Mixte')],
        string="Modalité",
        default='onsite', required=True
    )
    location = fields.Char(string="Lieu (si présentiel)")
    venue_url = fields.Char(string="URL (si e-learning)")

    # Budget & statut
    budget_amount = fields.Float(string="Budget alloué")
    state = fields.Selection(
        [('planned', 'Prévue'), ('in_progress', 'En cours'),
         ('done', 'Réalisée'), ('cancelled', 'Annulée')],
        default='planned', tracking=True
    )

    # Info
    participants_count = fields.Integer(
        string="Participants",
        compute='_compute_participants_count',
        store=False
    )

    # -------------------------------------------------------------------------
    # COMPUTES / CONSTRAINTS
    # -------------------------------------------------------------------------
    @api.depends('target_user_ids', 'target_profile_ids.employee_id.user_id')
    def _compute_participants_count(self):
        for rec in self:
            user_ids = set(rec.target_user_ids.ids)
            for prof in rec.target_profile_ids:
                emp = prof.employee_id
                if emp and emp.user_id:
                    user_ids.add(emp.user_id.id)
            rec.participants_count = len(user_ids)

    @api.constrains('duration', 'duration_unit')
    def _check_duration(self):
        for rec in self:
            if rec.duration and not rec.duration_unit:
                raise ValidationError(_("Veuillez renseigner l'unité de durée (heures/jours)."))
            if rec.duration is not None and rec.duration < 0:
                raise ValidationError(_("La durée doit être positive."))

    @api.constrains('budget_amount')
    def _check_budget(self):
        for rec in self:
            if rec.budget_amount is not None and rec.budget_amount < 0:
                raise ValidationError(_("Le budget ne peut pas être négatif."))

    # (Optionnel) éviter de mélanger les deux modes cible
    @api.constrains('target_user_ids', 'target_profile_ids')
    def _check_unique_target_mode(self):
        for rec in self:
            if rec.target_user_ids and rec.target_profile_ids:
                raise ValidationError(_("Choisissez soit des utilisateurs, soit des profils, pas les deux."))

    # -------------------------------------------------------------------------
    # STATE ACTIONS
    # -------------------------------------------------------------------------
    def action_set_planned(self):
        self.write({'state': 'planned'})
        return True

    def action_start(self):
        self.write({'state': 'in_progress'})
        return True

    def action_done(self):
        self.write({'state': 'done'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True

    # -------------------------------------------------------------------------
    # NOTIFICATION HELPERS (EMAIL-ONLY, hors chatter)
    # -------------------------------------------------------------------------
    def _notification_partners(self):
        """
        Retourne les res.partner destinataires (depuis target_user_ids et/ou target_profile_ids).
        Avertit si des profils n'ont pas d'utilisateur lié.
        Lève une UserError si aucun destinataire valide.
        """
        self.ensure_one()
        partners = self.env['res.partner'].browse()
        missing_profiles = []

        # Users -> partners
        partners |= self.target_user_ids.mapped('partner_id')

        # Profiles -> employee -> user -> partner
        for prof in self.target_profile_ids:
            emp = prof.employee_id
            if emp and emp.user_id and emp.user_id.partner_id:
                partners |= emp.user_id.partner_id
            else:
                missing_profiles.append(prof.display_name or _("(Profil sans utilisateur)"))

        partners = partners.filtered(lambda p: p.email)  # email only

        if not partners:
            raise UserError(_("Aucun destinataire valide : ajoutez des utilisateurs "
                              "ou des profils dont l’employé est lié à un utilisateur avec une adresse email."))

        if missing_profiles:
            self.env.user.notify_warning(
                title=_("Notification partielle"),
                message=_("Profils ignorés (pas d’utilisateur lié) : %s") % ", ".join(missing_profiles),
                sticky=False,
            )
        return partners

    def _build_mail_subject_body(self):
        """Construit (subject, body_html) pour l'email."""
        self.ensure_one()
        unit = dict(self._fields['duration_unit'].selection).get(self.duration_unit or '', '')
        date_txt = self.planned_date and self.planned_date.strftime('%d/%m/%Y') or '-'

        if self.location_type == 'onsite':
            loc_label = _("Présentiel")
            loc_txt = self.location or '-'
        elif self.location_type == 'elearning':
            loc_label = _("E-learning")
            loc_txt = self.venue_url or '-'
        else:
            loc_label = _("Mixte")
            parts = [self.location or '', self.venue_url or '']
            loc_txt = " / ".join([p for p in parts if p]) or '-'

        subject = _("Invitation formation: %s") % (self.name or '')

        # Simple HTML body
        body = """
            <div>
                <p><b>{lbl_training}</b> {name}</p>
                <p><b>{lbl_date}</b> {date}</p>
                <p><b>{lbl_duration}</b> {dur} {unit}</p>
                <p><b>{lbl_mode}</b> {mode}</p>
                <p><b>{lbl_place}</b> {place}</p>
        """.format(
            lbl_training=_("Formation :"),
            name=(self.name or ''),
            lbl_date=_("Date prévue :"),
            date=date_txt,
            lbl_duration=_("Durée :"),
            dur=(self.duration or 0),
            unit=unit,
            lbl_mode=_("Modalité :"),
            mode=loc_label,
            lbl_place=_("Lieu/URL :"),
            place=loc_txt,
        )

        if self.objective:
            body += "<p><b>%s</b> %s</p>" % (_("Objectif :"), (self.objective or '').replace('\n', '<br/>'))

        body += "<p>%s</p>" % _("Merci de confirmer votre disponibilité par retour d'email.")
        body += "</div>"

        return subject, body

    # -------------------------------------------------------------------------
    # PUBLIC BUTTON: SEND EMAIL (outside chatter)
    # -------------------------------------------------------------------------
    def action_notify_participants(self):
        """
        Envoie des emails aux destinataires (sans poster dans le chatter).
        - Crée des mail.mail (un par destinataire) et tente un envoi immédiat
          si la méthode send() est disponible, sinon laisse la file d'attente/cron.
        """
        Mail = self.env['mail.mail'].sudo()
        total = 0

        for plan in self:
            partners = plan._notification_partners()
            subject, body_html = plan._build_mail_subject_body()

            # Choisir un "email_from" correct
            email_from = (plan.env.user.company_id.email or
                          plan.env.user.email or
                          plan.env.company.email or
                          False)
            if not email_from:
                # Pas bloquant mais informatif (les serveurs sortants typiques exigent un from)
                plan.env.user.notify_warning(
                    title=_("Expéditeur manquant"),
                    message=_("Aucune adresse expéditeur trouvée (utilisateur / société)."),
                    sticky=False,
                )

            for partner in partners:
                # sécurité: on envoie uniquement si l'email est défini
                if not partner.email:
                    continue

                mail_vals = {
                    'email_from': email_from,
                    'email_to': partner.email,
                    'recipient_ids': [(4, partner.id)],
                    'subject': subject,
                    'body_html': body_html,
                    'auto_delete': True,  # supprime le mail après envoi
                }
                mail = Mail.create(mail_vals)
                # Essayer d'envoyer tout de suite si dispo (sinon le cron s'en chargera)
                if hasattr(mail, 'send'):
                    try:
                        mail.send()
                    except Exception:
                        # si l'envoi direct échoue, on laisse le cron tenter plus tard
                        pass
                total += 1

        # Toast de confirmation
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Emails créés'),
                'message': _('%s email(s) préparé(s) pour envoi (immédiat ou via la file d’attente).') % total,
                'type': 'success',
                'sticky': False,
            }
        }
