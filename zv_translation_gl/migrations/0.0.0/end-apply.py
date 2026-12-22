from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """En cada cambio de versión, con todos los módulos ya cargados."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["ir.module.module"]._zv_gl_apply()
