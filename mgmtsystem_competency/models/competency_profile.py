from odoo import models, fields, api, _
from datetime import date, timedelta

# Simple référentiel de compétences
class MgmtCompetency(models.Model):
    _name = "mgmtsystem.competency"
    _description = "Compétence (référentiel)"
    _order = "name"

    name = fields.Char("Compétence", required=True, index=True)
    category = fields.Selection([
        ("technique", "Technique"),
        ("securite", "Sécurité"),
        ("management", "Management"),
        ("autre", "Autre"),
    ], string="Catégorie", default="technique", index=True)
    description = fields.Text("Description")
    active = fields.Boolean(default=True)


# Fiche de compétences par collaborateur
class MgmtCompetencyProfile(models.Model):
    _name = "mgmtsystem.competency.profile"
    _description = "Fiche de compétences"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "employee_id"

    employee_id = fields.Many2one("hr.employee", string="Collaborateur", required=True, tracking=True)
    job_id = fields.Many2one("hr.job", string="Poste / Fonction", tracking=True, domain="[]")
    department_id = fields.Many2one("hr.department", string="Service", tracking=True)

    site_id = fields.Selection([
        ("siege", "Siège"),
        ("schiele_agadir", "Schiele Agadir"),
        ("schiele_fes", "Schiele Fès"),
        ("schiele_marrakech", "Schiele Marrakech"),
        ("schiele_tanger", "Schiele Tanger"),
    ], string="Site", tracking=True)

    # Lignes de compétences (requis vs actuel)
    profile_skill_ids = fields.One2many("mgmtsystem.competency.profile.skill", "profile_id", string="Compétences")
    certification_ids = fields.One2many("mgmtsystem.competency.profile.cert", "profile_id", string="Certifications / Diplômes")

    gap_count = fields.Integer(string="Écarts (nb)", compute="_compute_gap_count", store=True)
    note = fields.Text(string="Remarques")

    def action_print_competency_profile(self):
        self.ensure_one()
        return self.env.ref(
            'mgmtsystem_competency.action_report_competency_profile'
        ).report_action(self)

    @api.depends("profile_skill_ids.gap")
    def _compute_gap_count(self):
        for rec in self:
            rec.gap_count = sum(1 for line in rec.profile_skill_ids if (line.gap or 0) > 0)

    @api.onchange("employee_id")
    def _onchange_employee_related(self):
        for rec in self:
            if rec.employee_id:
                rec.job_id = rec.employee_id.job_id.id if rec.employee_id.job_id else False
                rec.department_id = rec.employee_id.department_id.id if rec.employee_id.department_id else False

    # Cron: notifier les certifications proches d'expiration
    def cron_notify_expiring_certs(self):
        today = date.today()
        deadline = today + timedelta(days=30)
        Cert = self.env["mgmtsystem.competency.profile.cert"]
        expiring = Cert.search([
            ("valid_until", "!=", False),
            ("valid_until", ">=", today),
            ("valid_until", "<=", deadline),
        ])
        todo_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        for cert in expiring:
            profile = cert.profile_id
            # évite les doublons d'activité pour la même cert et le même jour
            existing = self.env["mail.activity"].search([
                ("res_model", "=", "mgmtsystem.competency.profile"),
                ("res_id", "=", profile.id),
                ("summary", "=", _("Certification proche d'expiration: %s") % (cert.name or "")),
            ], limit=1)
            if existing:
                continue
            vals = {
                "res_model_id": self.env["ir.model"]._get_id("mgmtsystem.competency.profile"),
                "res_id": profile.id,
                "activity_type_id": todo_type.id if todo_type else False,
                "summary": _("Certification proche d'expiration: %s") % (cert.name or ""),
                "note": _("La certification « %s » expire le %s.") % (cert.name or "", cert.valid_until),
                "user_id": profile.employee_id.user_id.id or self.env.user.id,
                "date_deadline": cert.valid_until,
            }
            self.env["mail.activity"].create(vals)


# Détail des compétences (requis vs actuel) + écart
class MgmtCompetencyProfileSkill(models.Model):
    _name = "mgmtsystem.competency.profile.skill"
    _description = "Détail de compétence (fiche)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    profile_id = fields.Many2one("mgmtsystem.competency.profile", string="Fiche", required=True, ondelete="cascade")
    skill_id = fields.Many2one("mgmtsystem.competency", string="Compétence", required=True)

    # Échelle 1..5
    required_level = fields.Selection([
        ("1","1 - Débutant"),
        ("2","2"),
        ("3","3 - Intermédiaire"),
        ("4","4"),
        ("5","5 - Expert")
    ], string="Niveau requis")

    current_level = fields.Selection([
        ("1","1 - Débutant"),
        ("2","2"),
        ("3","3 - Intermédiaire"),
        ("4","4"),
        ("5","5 - Expert")
    ], string="Niveau actuel")

    category_filter_id = fields.Many2one(
        'mgmtsystem.competency.category',
        string='Catégorie (filtre)'
    )
    gap = fields.Integer(string="Écart (requis - actuel)", compute="_compute_gap", store=True)
    comment = fields.Text(string="Commentaire")

    @api.depends("required_level", "current_level")
    def _compute_gap(self):
        for rec in self:
            try:
                req = int(rec.required_level or "0")
                cur = int(rec.current_level or "0")
            except Exception:
                req, cur = 0, 0
            rec.gap = max(req - cur, 0)


# Certifications / Diplômes
class MgmtCompetencyProfileCert(models.Model):
    _name = "mgmtsystem.competency.profile.cert"
    _description = "Certification / Diplôme"

    profile_id = fields.Many2one("mgmtsystem.competency.profile", string="Fiche", required=True, ondelete="cascade")
    name = fields.Char("Intitulé", required=True)
    valid_from = fields.Date("Valide depuis")
    valid_until = fields.Date("Échéance de validité")
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'mgmt_comp_profile_cert_attach_rel',   # nom de table relation M2M
        'cert_id',
        'attachment_id',
        string='Pièces jointes',
        help='Pièces jointes liées à cette certification.'
    )
    days_to_expiry = fields.Integer("Jours restants", compute="_compute_days_to_expiry", store=False)
    is_expiring = fields.Boolean("Bientôt expirée", compute="_compute_days_to_expiry", store=False)

    @api.depends("valid_until")
    def _compute_days_to_expiry(self):
        today = date.today()
        for rec in self:
            if rec.valid_until:
                delta = (rec.valid_until - today).days
                rec.days_to_expiry = delta
                rec.is_expiring = delta <= 30
            else:
                rec.days_to_expiry = 0
                rec.is_expiring = False
