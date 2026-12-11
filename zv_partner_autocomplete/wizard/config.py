"""Configuración del servicio en un asistente propio.

No hereda res.config.settings porque su vista cambia entre Odoo 16 y 17+;
un formulario sencillo funciona igual en todas las versiones.
"""

from odoo import _, api, fields, models

from ..models.api_cliente import PARAM_CLAVE, PARAM_PREFIJO_VAT, PARAM_URL, URL_DEFECTO


class ZvPartnerAutocompleteConfig(models.TransientModel):
    _name = 'zv.partner.autocomplete.config'
    _description = 'Configuración del autocompletado de empresas'

    url = fields.Char('URL de la API', required=True)
    api_key = fields.Char('Clave de la API')
    prefijo_vat = fields.Boolean(
        'Añadir «ES» al NIF',
        help='Guarda el NIF como ESB12345678 (formato de IVA intracomunitario '
             'que esperan l10n_es y el SII). Desmarcado, como B12345678.')

    @api.model
    def default_get(self, campos):
        valores = super().default_get(campos)
        parametros = self.env['ir.config_parameter'].sudo()
        valores.update(
            url=parametros.get_param(PARAM_URL) or URL_DEFECTO,
            api_key=parametros.get_param(PARAM_CLAVE) or False,
            prefijo_vat=parametros.get_param(PARAM_PREFIJO_VAT, '1') not in ('0', 'False', 'false', ''),
        )
        return valores

    def _guardar(self):
        self.ensure_one()
        parametros = self.env['ir.config_parameter'].sudo()
        parametros.set_param(PARAM_URL, (self.url or URL_DEFECTO).strip().rstrip('/'))
        parametros.set_param(PARAM_CLAVE, (self.api_key or '').strip())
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
