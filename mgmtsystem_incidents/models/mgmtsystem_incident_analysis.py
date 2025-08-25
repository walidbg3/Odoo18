# /opt/odoo18/custom-addons/mgmtsystem/mgmtsystem_incidents/models/mgmtsystem_incident_analysis.py
from odoo import models, fields, api, _
from odoo.exceptions import UserError, AccessError
# test coment 
class MgmtsystemIncidentAnalysis(models.Model):
    _name = 'mgmtsystem.incident.analysis'
    _description = "Analyse d'incident"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string="Référence", readonly=True, copy=False, default=lambda self: self.env['ir.sequence'].next_by_code('mgmtsystem.incident.analysis'))
    incident_id = fields.Many2one('mgmtsystem.incident', string="Incident concerné", required=True, ondelete='restrict', tracking=True)
    risk_id = fields.Many2one('mgmtsystem.risk', string="Risque associé", tracking=True)
    # Contexte (snapshots utiles pour filtres/rapports)
    site_id = fields.Selection(related='incident_id.site_id', string='Site', store=True)
    service = fields.Selection(related='incident_id.service', string='Service', store=True)
    responsable_id = fields.Many2one(related='incident_id.responsable_id', string="Responsable désigné", store=True)

    # Analyse des causes (5 Pourquoi) + cause racine
    causes_summary = fields.Text(string="Analyse des causes")
    root_cause = fields.Text(string="Cause racine")

    # Impact sur le risque
    impact_on_risk = fields.Selection([
        ('increase', 'Augmente'),
        ('decrease', 'Diminue'),
        ('none', 'Aucun impact'),
    ], string="Impact sur le risque", tracking=True, required=True, default='none', index=True)

    # Recommandations
    recommendations = fields.Text(string="Recommandations")

    # Documents (si tu préfères des pièces dans le chatter, garde juste mail.thread)
    analysis_attachment_ids = fields.Many2many(
        'ir.attachment', 'incident_analysis_attachment_rel',
        'analysis_id', 'attachment_id', string="Documents d’analyse"
    )

    # ---------- Notifications ciblées (Inbox) sans followers ----------
    def _partners_of_qse_group(self):
        grp = self.env.ref('mgmtsystem_incidents.group_incident_qse', raise_if_not_found=False)
        return grp and grp.users.mapped('partner_id').ids or []

    def _post_inbox(self, body, partner_ids):
        # évite d’auto-notifier l’auteur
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

    @api.model
    def create(self, vals):
        rec = super().create(vals)
        # Notifier Responsable + QSE à la création
        targets = []
        targets += rec._partners_of_qse_group()
        if rec.responsable_id and rec.responsable_id.partner_id:
            targets.append(rec.responsable_id.partner_id.id)
        if targets:
            body = _("Analyse créée pour l’incident %(ref)s (#%(id)d).") % {
                'ref': rec.incident_id.name or rec.incident_id.display_name,
                'id': rec.incident_id.id
            }
            rec._post_inbox(body, targets)
        return rec

    # ---------- Bouton: créer un plan d’actions pré-rempli ----------
    
    def action_create_action_plan(self):
        self.ensure_one()
        if not self.risk_id:
            raise UserError(_("Veuillez d’abord sélectionner un risque associé."))

        # Construire un nom d’action parlant
        base = _("Action suite à l’incident %(ref)s") % {'ref': (self.incident_id.name or '')}
        details = []
        if self.root_cause:
            details.append(_("Cause racine: %s") % self.root_cause)
        if self.recommendations:
            details.append(_("Recommandations: %s") % self.recommendations)
        description = ("\n\n".join(details)) if details else False

        # Dates par défaut : aujourd'hui & +14 jours
        today = fields.Date.context_today(self)
        due = today + relativedelta(days=14)

        ctx = {
            'default_name': base,
            'default_risk_id': self.risk_id.id,
            'default_responsible_id': (self.responsable_id.id if self.responsable_id else False),  # ← champ côté action
            'default_start_date': fields.Date.to_string(today),
            'default_due_date': fields.Date.to_string(due),
        }
        if description:
            ctx['default_description'] = description  # si le modèle d’action a 'description'; sinon enlève

        return {
            'type': 'ir.actions.act_window',
            'name': _("Plan d’actions"),
            'res_model': 'mgmtsystem.risk.action',
            'view_mode': 'form',
            'target': 'current',
            'context': ctx,
        }
