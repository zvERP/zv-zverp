"""Textos de Python y JavaScript.

Odoo los lee directamente del i18n/*.po de cada módulo, no de la base de datos:
hay que añadirles los nuestros al leerlos. Solo afecta al gallego."""
from pathlib import Path

from odoo.tools import translate

TRANSLATIONS = Path(__file__).resolve().parent / "translations"


def po_path(module_name):
    path = TRANSLATIONS / f"{module_name}.po"
    return str(path) if path.is_file() else None


def is_galician(lang):
    return bool(lang) and lang.split("_")[0] == "gl"


if not hasattr(translate.CodeTranslations, "_zv_gl_original"):
    _original = translate.CodeTranslations._get_code_translations

    def _get_code_translations(module_name, lang, filter_func):
        result = _original(module_name, lang, filter_func)
        path = po_path(module_name) if is_galician(lang) else None
        if path:
            with open(path, "rb") as fileobj:
                ours = translate.CodeTranslations._read_code_translations_file(fileobj, filter_func)
            result = {**ours, **result}  # manda lo que ya traiga el módulo
        return result

    translate.CodeTranslations._zv_gl_original = staticmethod(_original)
    translate.CodeTranslations._get_code_translations = staticmethod(_get_code_translations)
    # Lo que se hubiera leído antes de cargar este módulo.
    translate.code_translations.python_translations.clear()
    translate.code_translations.web_translations.clear()
