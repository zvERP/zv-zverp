"""Configuración del servicio en un asistente propio.

No hereda res.config.settings porque su vista cambia entre Odoo 16 y 17+;
un formulario sencillo funciona igual en todas las versiones.
"""

from odoo import _, api, fields, models

from ..models.api_cliente import (
    PARAM_CLAVE, PARAM_PREFIJO_VAT, PARAM_URL, URL_DEFECTO, clave_del_servidor,
)


class ZvPartnerAutocompleteConfig(models.TransientModel):
    _name = 'zv.partner.autocomplete.config'
    _description = 'Configuración del autocompletado de empresas'

    url = fields.Char(
        'URL de la API',
        help='Vacía: la del servidor (odoo.conf) o, si no hay, %s.' % URL_DEFECTO)
    api_key = fields.Char(
        'Clave de la API',
        help='Vacía: la clave común del servidor (odoo.conf), si la hay.')
    origen_clave = fields.Char('Clave en uso', readonly=True)
    prefijo_vat = fields.Boolean(
        'Añadir «ES» al NIF',
        help='Guarda el NIF como ESB12345678 (formato de IVA intracomunitario '
             'que esperan l10n_es y el SII). Desmarcado, como B12345678.')

    @api.model
    def default_get(self, campos):
        valores = super().default_get(campos)
        parametros = self.env['ir.config_parameter'].sudo()
        clave = parametros.get_param(PARAM_CLAVE) or False
        if clave:
            origen = _('La de esta base de datos.')
        elif clave_del_servidor():
            origen = _('La común del servidor (deje la clave vacía para seguir usándola).')
        else:
            origen = _('Ninguna: el autocompletado no funcionará hasta indicar una clave.')
        valores.update(
            url=parametros.get_param(PARAM_URL) or False,
            api_key=clave,
            origen_clave=origen,
            prefijo_vat=parametros.get_param(PARAM_PREFIJO_VAT, '1') not in ('0', 'False', 'false', ''),
        )
        return valores

    def _guardar(self):
        self.ensure_one()
        parametros = self.env['ir.config_parameter'].sudo()
        # Vacío borra el parámetro: vuelven a valer los del servidor.
        parametros.set_param(PARAM_URL, (self.url or '').strip().rstrip('/') or False)
        parametros.set_param(PARAM_CLAVE, (self.api_key or '').strip() or False)
        parametros.set_param(PARAM_PREFIJO_VAT, '1' if self.prefijo_vat else '0')

    def action_guardar(self):
        self._guardar()
        return {'type': 'ir.actions.act_window_close'}

    def action_probar(self):
        """Guarda y comprueba la clave contra el servicio."""
        self._guardar()
        estado = self.env['zv.partner.autocomplete.api'].estado()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Conexión correcta'),
                'message': _('Clave válida para el cliente «%s».') % (estado.get('cliente') or '?'),
                'type': 'success',
                'sticky': False,
            },
        }
