{
    'name': 'Management System - Gestion des Risques',
    'version': '1.0',
    'summary': 'Sous-module de gestion des risques pour Management System',
    'author': 'Walid',
    'category': 'Quality',
    'depends': ['base', 'mgmtsystem'],
    'data': [
        'security/ir.model.access.csv',
	'data/ir_sequence.xml',
        'views/mgmtsystem_risk_views.xml',
	'views/mgmtsystem_risk_evaluation_views.xml',
        'views/mgmtsystem_risk_action_views.xml',
        'views/mgmtsystem_risk_reevaluation_views.xml',
	'views/mgmtsystem_risk_regulatory_views.xml', 
	'views/mgmtsystem_risk_reports.xml',
    ],
    'demo': [
	'data/demo.xml',
    ],
    'installable': True,
    'application': False,
}
