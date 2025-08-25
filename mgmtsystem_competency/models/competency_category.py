# -*- coding: utf-8 -*-
from odoo import models, fields

class CompetencyCategory(models.Model):
    _name = 'mgmtsystem.competency.category'
    _description = 'Competency Category'
    _order = 'sequence, name'

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code')
    sequence = fields.Integer(string='Séquence', default=10, index=True)
    parent_id = fields.Many2one(
        'mgmtsystem.competency.category', string='Catégorie parente', index=True)
    child_ids = fields.One2many(
        'mgmtsystem.competency.category', 'parent_id', string='Sous-catégories', copy=False)
    description = fields.Text(string='Description')  # <-- ajouté
    active = fields.Boolean(default=True)
