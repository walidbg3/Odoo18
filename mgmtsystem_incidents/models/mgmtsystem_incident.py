from odoo import models, fields, _,api
from odoo.exceptions import UserError, AccessError

class MgmtsystemIncident(models.Model):
    _name = 'mgmtsystem.incident'
    _description = 'Gestion des incidents'
    _order = 'date_incident desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string="N° d'incident",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.incident')
    )

    # --- Etat du workflow ---
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('analysis', 'Analyse'),
        ('to_approve_qse', 'En attente validation QSE'),
        ('approved', 'Validé'),
        ('rejected', 'À refaire'),
        ('closed', 'Clôturé'),
    ], string='État', default='draft', required=True, index=True, tracking=True, copy=False)


    type_incident = fields.Selection([
        ('incident', 'Incident'),
        ('non_conformite', 'Non-Conformité'),
        ('accident', 'Accident'),
        ('reclamation_client', 'Réclamation Client'),
        ('autre', 'Autre')
    ], string="Type", required=True, tracking=True)


    description = fields.Text(string="Description", required=True)
    date_incident = fields.Date(string="Date", required=True, tracking=True)
    lieu = fields.Char(string="Lieu")

    site_id = fields.Selection([
        ('siege', 'Siège'),
        ('schiele_agadir', 'Schiele Agadir'),
        ('schiele_fes', 'Schiele Fès'),
        ('schiele_marrakech', 'Schiele Marrakech'),
        ('schiele_tanger', 'Schiele Tanger'),
    ], string='Site', tracking=True)

    service = fields.Selection([
        ('it', 'IT'),
        ('sav', 'SAV'),
        ('commerciale', 'Commerciale'),
        ('achats', 'Achats'),
        ('compta', 'Comptabilité / Finance')
    ], string="Service", required=True, tracking=True)

    responsable_id = fields.Many2one('res.users', string="Responsable désigné", tracking=True)

    gravite = fields.Selection([
        ('1', 'Très faible'),
        ('2', 'Faible'),
        ('3', 'Modérée'),
        ('4', 'Élevée'),
        ('5', 'Critique')
    ], string="Gravité", required=True, tracking=True)

    impact = fields.Selection([
        ('1', 'Très faible'),
        ('2', 'Faible'),
        ('3', 'Modérée'),
        ('4', 'Élevée'),
        ('5', 'Critique')
    ], string="Impact", required=True, tracking=True)


    causes = fields.Text(string="Causes probables")

    attachment_ids = fields.Many2many(
        'ir.attachment',
        'incident_attachment_rel',
        'incident_id',
        'attachment_id',
        string="Pièces jointes"
    )

    risk_id = fields.Many2one('mgmtsystem.risk', string="Lien avec un risque identifié", tracking=True)

    # --- Affichage & recherche : "[CODE] libellé court" pour les dropdowns ---
    def name_get(self):
        """Affiche l'incident comme: [INC-AAAA-XXXX] <description courte|type>"""
        res = []
        type_map = dict(self._fields['type_incident'].selection)
        for rec in self:
            code = rec.name or ''  # séquence, ex: INC-2025-0001
            # libellé = 1ère ligne de description (60 chars max) sinon libellé du type
            label = (rec.description or '').strip().splitlines()[0]
            if not label:
                label = type_map.get(rec.type_incident, _("Incident"))
            if len(label) > 60:
                label = label[:60] + "…"
            display = f"[{code}] {label}" if code else label
            res.append((rec.id, display))
        return res

    @api.model
    def name_search(self, name, args=None, operator='ilike', limit=100):
        """Recherche par code (name/sequence) ou description."""
        args = list(args or [])
        if name:
            domain = ['|', ('name', operator, name), ('description', operator, name)]
            recs = self.search(domain + args, limit=limit)
        else:
            recs = self.search(args, limit=limit)
        return recs.name_get()


    def _partners_of_qse_group(self):
        grp = self.env.ref('mgmtsystem_incidents.group_incident_qse', raise_if_not_found=False)
        return grp and grp.users.mapped('partner_id').ids or []

    def _post_inbox(self, body, partner_ids):
        """Poste un commentaire qui déclenche une notif Inbox pour partner_ids (pas d’auto-follow)."""
        # enlever l'auteur courant des destinataires
        if self.env.user.partner_id:
            partner_ids = list(set(partner_ids) - {self.env.user.partner_id.id})
        if not partner_ids:
            return
        self.sudo().with_context(
            mail_post_autofollow=False,
            mail_notify_force_send=True,
            mail_notify_author=True,
        ).message_post(
            body=body,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=self.env.user.partner_id.id,
            partner_ids=partner_ids,
        )

    # --- Création : notifier Responsable + QSE
    @api.model
    def create(self, vals):
        rec = super().create(vals)
        qse_partners = rec._partners_of_qse_group()
        resp_partner = rec.responsable_id.partner_id.id if rec.responsable_id and rec.responsable_id.partner_id else None
        targets = qse_partners + ([resp_partner] if resp_partner else [])
        if targets:
            body = _(
                "Incident %(ref)s (#%(id)d) — Créé par %(author)s. "
                "Responsable: %(resp)s. État: Brouillon."
            ) % {
                'ref': rec.name or rec.display_name,
                'id': rec.id,
                'author': self.env.user.name,
                'resp': rec.responsable_id.name or _("(non défini)"),
            }
            rec._post_inbox(body, targets)
        return rec



    def _ensure_allowed(self, allowed_from=(), group_xmlid=None, action_label=""):
        if allowed_from and any(rec.state not in allowed_from for rec in self):
            raise UserError(_("Transition « %s » non permise depuis l'état actuel.") % (action_label or ''))
        if group_xmlid and not self.env.user.has_group(group_xmlid):
            raise AccessError(_("Droits insuffisants pour l'action « %s ».") % (action_label or ''))

    def _partners_of_group(self, xmlid):
        group = self.env.ref(xmlid, raise_if_not_found=False)
        return group.users.mapped('partner_id').ids if group else []

    def _notify_partner_ids(self):
        """Qui doit être notifié pour apparaître en Inbox, sans follow ?"""
        self.ensure_one()
        ids_set = set()
        # Tous les QSE
        ids_set.update(self._partners_of_group('mgmtsystem_incidents.group_incident_qse'))
        # Le responsable désigné (si présent)
        if self.responsable_id and self.responsable_id.partner_id:
            ids_set.add(self.responsable_id.partner_id.id)
        # (optionnel) le créateur de la fiche
        if self.create_uid and self.create_uid.partner_id:
            ids_set.add(self.create_uid.partner_id.id)
        # Évite d’auto-notifier l’auteur courant
        if self.env.user.partner_id:
            ids_set.discard(self.env.user.partner_id.id)
        return list(ids_set)

    def _state_label(self, value):
        sel = dict(self.fields_get(['state'])['state']['selection'])
        return sel.get(value, value)

    def _set_state_and_log(self, target, action_label=""):
        for rec in self:
            old = rec.state or '—'
            rec.with_context(tracking_disable=True).write({'state': target})

            # destinataires (QSE + responsable), pas besoin d'être followers
            partner_ids = set()
            g_qse = self.env.ref('mgmtsystem_incidents.group_incident_qse', raise_if_not_found=False)
            if g_qse:
                partner_ids.update(g_qse.users.mapped('partner_id').ids)
            if rec.responsable_id and rec.responsable_id.partner_id:
                partner_ids.add(rec.responsable_id.partner_id.id)
            if self.env.user.partner_id:
                partner_ids.discard(self.env.user.partner_id.id)
            partner_ids = list(partner_ids)

            # ✅ message en FR + numéro + id technique
            body = _(
                "Incident %(ref)s (#%(id)d) — Transition d'état : "
                "%(old)s → %(new)s"
            ) % {
                'ref': rec.name or rec.display_name,
                'id': rec.id,
                'old': rec._state_label(old),
                'new': rec._state_label(target),
            }

            # poster en sudo pour éviter le blocage des règles en états protégés
            rec.sudo().with_context(
                mail_post_autofollow=False,
                mail_notify_force_send=True,
                mail_notify_author=True,
            ).message_post(
                body=body,
                message_type="comment",
                subtype_xmlid="mail.mt_comment",
                author_id=self.env.user.partner_id.id,
                partner_ids=partner_ids or False,
            )
        return True


    # --- Alias (si ta vue appelle ces noms)
    def action_set_to_analysis(self):
        # Autorisé depuis draft
        self._ensure_allowed(allowed_from=("draft",), action_label="Passer en analyse")
        return self._set_state_and_log('analysis', action_label="Passer en analyse")

    # Vrai si l'utilisateur courant est le responsable assigné de l'incident
    is_responsable_user = fields.Boolean(
        string="Est le responsable assigné",
        compute="_compute_is_responsable_user"
    )

    @api.depends('responsable_id')
    def _compute_is_responsable_user(self):
        uid = self.env.user.id
        for rec in self:
            rec.is_responsable_user = bool(rec.responsable_id and rec.responsable_id.id == uid)

    # --- Soumission à la validation QSE (par le Responsable) : notifier QSE
    def action_submit_to_qse(self):
        self._ensure_allowed(allowed_from=("analysis",), action_label="Soumettre à la validation QSE")
        for rec in self:
            if not rec.responsable_id or rec.responsable_id.id != self.env.user.id:
                raise AccessError(_("Seul le responsable assigné peut soumettre à la validation QSE."))
            # 1) transition + log (tu as déjà _set_state_and_log)
            rec._set_state_and_log('to_approve_qse', action_label="Soumettre à la validation QSE")
            # 2) notif QSE
            qse_partners = rec._partners_of_qse_group()
            if qse_partners:
                body = _(
                    "Incident %(ref)s (#%(id)d) — Soumis à la validation QSE par %(resp)s."
                ) % {'ref': rec.name or rec.display_name, 'id': rec.id, 'resp': self.env.user.name}
                rec._post_inbox(body, qse_partners)
        return True

  
    # --- Approbation QSE : notifier le Responsable (bonus utile)
    def action_approve(self):
        self._ensure_allowed(allowed_from=("to_approve_qse",),
                             group_xmlid="mgmtsystem_incidents.group_incident_qse",
                             action_label="Approuver")
        for rec in self:
            rec._set_state_and_log('approved', action_label="Approuver")
            if rec.responsable_id and rec.responsable_id.partner_id:
                body = _(
                    "Incident %(ref)s (#%(id)d) — Approuvé par %(qse)s."
                ) % {'ref': rec.name or rec.display_name, 'id': rec.id, 'qse': self.env.user.name}
                rec._post_inbox(body, [rec.responsable_id.partner_id.id])
        return True




    def action_reject(self):
        # Autorisé depuis to_approve_qse + groupe QSE
        self._ensure_allowed(allowed_from=("to_approve_qse",),
                             group_xmlid="mgmtsystem_incidents.group_incident_qse",
                             action_label="Refuser")
        return self._set_state_and_log('rejected', action_label="Refuser")

    def action_close(self):
        # Autorisé depuis approved ou rejected + groupe QSE (à adapter si besoin)
        self._ensure_allowed(allowed_from=("approved", "rejected"),
                             group_xmlid="mgmtsystem_incidents.group_incident_qse",
                             action_label="Clôturer")
        return self._set_state_and_log('closed', action_label="Clôturer")

    # ...
    analysis_ids = fields.One2many('mgmtsystem.incident.analysis', 'incident_id', string="Analyses")
    analysis_count = fields.Integer(string="Nb. analyses", compute="_compute_analysis_count", store=False)
 
    @api.depends('analysis_ids') 
    def _compute_analysis_count(self): 
        for rec in self: 
            rec.analysis_count = len(rec.analysis_ids)

