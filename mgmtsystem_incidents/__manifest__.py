{
    "name": "Management System - Gestion des Incidents",
    "version": "1.0",
    "summary": "Centralisation et suivi des incidents, anomalies ou non-conformités + règles QSE",
    "category": "Quality",
    "author": "Walid",
    "depends": ["base","mail", 'mgmtsystem', "mgmtsystem_risks"],
    "data": [
	"security/groups.xml",
	"security/rules.xml",
	"data/sequence.xml",
        "security/ir.model.access.csv",
        "views/mgmtsystem_incident_views.xml",
	"views/mgmtsystem_incident_state_views.xml",
	"views/mgmtsystem_incident_analysis_views.xml"
    ],
    "installable": True,
    "application": True
}
