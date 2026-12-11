"""Cliente HTTP de la API v2 de empresas (https://empresas.z3r3v3r.com/api/v2)."""

import logging

import requests

from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.tools import config

_logger = logging.getLogger(__name__)

PARAM_URL = 'zv_partner_autocomplete.url'
PARAM_CLAVE = 'zv_partner_autocomplete.api_key'
PARAM_PREFIJO_VAT = 'zv_partner_autocomplete.prefijo_vat'
URL_DEFECTO = 'https://empresas.z3r3v3r.com/api/v2'
TIMEOUT = 8
# Valores del servidor en odoo.conf ([options]), comunes a todas sus bases. Se
# usan cuando la base no tiene los suyos. En Kubernetes llegan como
# ODOO__zv_partner_autocomplete_api_key desde un Secret.
OPCION_URL = 'zv_partner_autocomplete_url'
OPCION_CLAVE = 'zv_partner_autocomplete_api_key'


def clave_del_servidor():
    return (config.get(OPCION_CLAVE) or '').strip()


def url_del_servidor():
    return (config.get(OPCION_URL) or '').strip()


class ZvPartnerAutocompleteApi(models.AbstractModel):
    _name = 'zv.partner.autocomplete.api'
    _description = 'Cliente de la API de empresas del Registro Mercantil'

    @api.model
    def _configuracion(self):
        """URL y clave: las de la base; si no tiene, las del servidor."""
        parametros = self.env['ir.config_parameter'].sudo()
        url = (parametros.get_param(PARAM_URL) or url_del_servidor() or URL_DEFECTO).strip().rstrip('/')
        clave = (parametros.get_param(PARAM_CLAVE) or '').strip() or clave_del_servidor()
        return url, clave

    @api.model
    def _get(self, recurso, params=None):
        """GET a la API. Devuelve el JSON, o None si la respuesta es 404."""
        url, clave = self._configuracion()
        if not clave:
            raise UserError(_(
                'Falta la clave de la API de empresas. Configúrela en '
                'Ajustes → Autocompletado de empresas.'))
        try:
            respuesta = requests.get(
                '%s/%s' % (url, recurso),
                params=params,
                headers={'X-Api-Key': clave, 'Accept': 'application/json'},
                timeout=TIMEOUT,
            )
        except requests.exceptions.Timeout as error:
            raise UserError(_('El servicio de empresas ha tardado demasiado en responder.')) from error
        except requests.exceptions.RequestException as error:
            _logger.warning('API de empresas %s: %s', url, error)
            raise UserError(_('El servicio de empresas no está disponible ahora mismo.')) from error

        try:
            datos = respuesta.json()
        except ValueError:
            datos = {}
        if not isinstance(datos, dict):
            datos = {}
        if respuesta.status_code == 404:
            return None
        if respuesta.status_code == 401:
            raise UserError(_('El servicio de empresas ha rechazado la clave: %s') % (
                datos.get('error') or respuesta.reason))
        if respuesta.status_code >= 400 or not datos:
            _logger.warning('API de empresas %s/%s: HTTP %s %s', url, recurso,
                            respuesta.status_code, datos.get('error'))
            raise UserError(datos.get('error') or _(
                'El servicio de empresas ha devuelto un error (HTTP %s).') % respuesta.status_code)
        return datos

    @api.model
    def buscar(self, texto, limite=8):
        """Empresas cuyo nombre empieza por el texto, o la del NIF si lo es."""
        datos = self._get('buscar.php', {'q': texto, 'limite': limite})
        return (datos or {}).get('resultados') or []

    @api.model
    def empresa(self, nif):
        """Empresa por NIF, o None si el servicio no la conoce."""
        datos = self._get('empresa.php', {'nif': nif})
        return datos.get('empresa') if datos else None

    @api.model
    def estado(self):
        return self._get('estado.php') or {}
