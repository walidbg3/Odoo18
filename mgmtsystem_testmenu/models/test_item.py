from odoo import models, fields

class TestItem(models.Model):
    _name = "test.item"
    _description = "Item de test"

    name = fields.Char(string="Nom", required=True)
