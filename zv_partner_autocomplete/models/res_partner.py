import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .api_cliente import PARAM_PREFIJO_VAT

# Contactos que «Completar desde el Registro Mercantil» admite de una vez:
# cada uno es una petición a la API.
MAXIMO_COMPLETAR = 200
NIF_ES = re.compile(r'^([A-W]\d{7}[0-9A-J]|\d{8}[A-Z]|[XYZ]\d{7}[A-Z])$')


def nif_espanol(vat):
    """NIF sin prefijo ES ni separadores, o False si no es español."""
    nif = re.sub(r'[\s.\-/]', '', (vat or '').upper())
    if len(nif) == 11 and nif.startswith('ES'):
        nif = nif[2:]
    return nif if NIF_ES.match(nif) else False


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # No se guarda: solo sirve para elegir la empresa y se vacía al hacerlo.
    zv_empresa_registro_id = fields.Many2one(
        'zv.empresa.registro',
        string='Registro Mercantil',
        compute='_compute_zv_empresa_registro_id',
        inverse='_inverse_zv_empresa_registro_id',
        readonly=False,
        store=False,
    )

    def _compute_zv_empresa_registro_id(self):
        self.zv_empresa_registro_id = False

    def _inverse_zv_empresa_registro_id(self):
        pass

    @api.model
    def _zv_vat(self, nif):
        prefijo = self.env['ir.config_parameter'].sudo().get_param(PARAM_PREFIJO_VAT, '1')
        return ('ES' + nif) if prefijo not in ('0', 'False', 'false', '') else nif

    @api.model
    def _zv_valores_empresa(self, empresa):
        """Valores de res.partner a partir de los datos de la API."""
        pais = self.env['res.country'].search([('code', '=', (empresa.get('pais') or 'ES').upper())], limit=1)
        provincia = self.env['res.country.state']
        iso = empresa.get('provincia_iso') or ''
        if pais and iso.startswith(pais.code + '-'):
            provincia = provincia.search([
                ('country_id', '=', pais.id), ('code', '=', iso.split('-', 1)[1]),
            ], limit=1)
        valores = {
            'name': empresa.get('nombre'),
            'vat': self._zv_vat(empresa['nif']) if empresa.get('nif') else False,
            'street': empresa.get('domicilio'),
            'zip': empresa.get('codigo_postal'),
            'city': empresa.get('localidad'),
            'country_id': pais.id,
            'state_id': provincia.id,
            'website': empresa.get('web'),
            'email': empresa.get('email'),
        }
        return {campo: valor for campo, valor in valores.items() if valor}

    @api.onchange('zv_empresa_registro_id')
    def _onchange_zv_empresa_registro_id(self):
        empresa = self.zv_empresa_registro_id
        if not empresa:
            return None
        valores = self._zv_valores_empresa(empresa.datos())
        valores['is_company'] = True
        if 'company_type' in self._fields:
            valores['company_type'] = 'company'
        # El país antes que la provincia: cambiar el país vacía la provincia.
        self.update({k: v for k, v in valores.items() if k != 'state_id'})
        if valores.get('state_id'):
            self.state_id = valores['state_id']
        self.zv_empresa_registro_id = False

        nif = nif_espanol(valores.get('vat'))
        if not nif:
            return None
        dominio = [('vat', 'in', [nif, 'ES' + nif]), ('parent_id', '=', False)]
        if self._origin.id:
            dominio.append(('id', '!=', self._origin.id))
        existente = self.with_context(active_test=False).search(dominio, limit=1)
        if existente:
            return {'warning': {
                'title': _('Empresa ya registrada'),
                'message': _('Ya existe un contacto con el NIF %(nif)s: %(nombre)s.',
                             nif=nif, nombre=existente.display_name),
            }}
        return None

    def action_zv_completar_registro(self):
        """Rellena los campos vacíos de los contactos con NIF español."""
        if len(self) > MAXIMO_COMPLETAR:
            raise UserError(_('Seleccione como máximo %s contactos cada vez.') % MAXIMO_COMPLETAR)
        api_empresas = self.env['zv.partner.autocomplete.api']
        actualizados = sin_cambios = sin_datos = sin_nif = 0
        for partner in self:
            nif = nif_espanol(partner.vat)
            if not nif:
                sin_nif += 1
                continue
            empresa = api_empresas.empresa(nif)
            if not empresa:
                sin_datos += 1
                continue
            valores = partner._zv_valores_empresa(empresa)
            # Solo lo que falta: el nombre y el NIF del contacto no se tocan.
            valores = {campo: valor for campo, valor in valores.items()
                       if campo not in ('name', 'vat') and not partner[campo]}
            if valores.get('state_id') and 'country_id' not in valores \
                    and partner.country_id.id != self.env['res.country.state'].browse(valores['state_id']).country_id.id:
                del valores['state_id']
            if valores:
                partner.write(valores)
                actualizados += 1
            else:
                sin_cambios += 1

        mensaje = _('%s contactos actualizados.') % actualizados
        if sin_cambios:
            mensaje += ' ' + _('%s ya tenían todos los datos.') % sin_cambios
        if sin_datos:
            mensaje += ' ' + _('%s sin datos en el registro.') % sin_datos
        if sin_nif:
            mensaje += ' ' + _('%s sin NIF español.') % sin_nif
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Registro Mercantil'),
                'message': mensaje,
                'type': 'success' if actualizados or sin_cambios else 'warning',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }
