# -*- coding: utf-8 -*-
from odoo import models, fields

class CompetencyCategory(models.Model):
    _name = 'mgmtsystem.competency.category'
    _description = 'Catégorie de compétence'
    _order = 'sequence, name'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    description = fields.Text()
    color = fields.Integer(string="Couleur")

# ... ton modèle existant mgmtsystem.competency est déjà défini ici ...
class Competency(models.Model):
    _name = 'mgmtsystem.competency'
    _description = 'Référentiel de compétences'
    # (tes champs déjà en place...)
    # Ajoute :
    category_id = fields.Many2one(
        'mgmtsystem.competency.category',
        string='Catégorie',
        ondelete='restrict',
        index=True,
    )

