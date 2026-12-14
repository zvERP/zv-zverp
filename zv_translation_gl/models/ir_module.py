import logging

from odoo import api, models
from odoo.tools.translate import TranslationImporter

from ..code_translations import is_galician, po_path

_logger = logging.getLogger(__name__)
LANG = "gl_ES"


class IrModuleModule(models.Model):
    _inherit = "ir.module.module"

    @api.model
    def _load_module_terms(self, modules, langs, overwrite=False, **kwargs):
        """Al instalar un módulo o activar el idioma, carga también nuestros textos."""
        res = super()._load_module_terms(modules, langs, overwrite=overwrite, **kwargs)
        self._zv_gl_load(modules, [lang for lang in langs if is_galician(lang)], overwrite)
        return res

    @api.model
    def _zv_gl_load(self, modules, langs, overwrite=False):
        importer = TranslationImporter(self.env.cr, verbose=False)
        count = 0
        for module_name in modules:
            path = po_path(module_name)
            for lang in langs if path else []:
                importer.load_file(path, lang)
                count += 1
        if count:
            importer.save(overwrite=overwrite)
            _logger.info("Galego: cargados os textos de %s módulos", count)

    @api.model
    def _zv_gl_apply(self, overwrite=False):
        """Activa el gallego y carga los textos de todo lo instalado.

        Con overwrite=False no pisa lo que ya esté traducido en la base."""
        self.env["res.lang"]._activate_lang(LANG)
        installed = self.sudo().search([("state", "in", ("installed", "to install", "to upgrade"))])
        self._load_module_terms(installed.mapped("name"), [LANG], overwrite=overwrite)
