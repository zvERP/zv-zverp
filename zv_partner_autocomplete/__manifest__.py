{
    'name': 'Autocompletado de empresas (Registro Mercantil)',
    'summary': 'Busca sociedades españolas por nombre o NIF y rellena la ficha del contacto',
    # Sin prefijo de serie: Odoo antepone la suya (16.0.1.0.0, 18.0.1.0.0…).
    'version': '1.0.0',
    'category': 'Sales/CRM',
    'author': 'zvERP',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
        'wizard/config_views.xml',
        'data/actions.xml',
    ],
    'installable': True,
    'application': False,
}
