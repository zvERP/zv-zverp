from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tools import config

from ..models.api_cliente import OPCION_CLAVE, OPCION_URL, PARAM_CLAVE, PARAM_PREFIJO_VAT, PARAM_URL, URL_DEFECTO

REQUESTS_GET = 'odoo.addons.zv_partner_autocomplete.models.api_cliente.requests.get'

FURGO = {
    'nif': 'B05887054', 'nombre': 'FURGO CEUTA SL', 'razon_social': 'FURGO CEUTA SL',
    'domicilio': 'C/ DUARTE, 4', 'codigo_postal': '51001', 'localidad': 'CEUTA',
    'provincia': 'CEUTA', 'provincia_iso': 'ES-CE', 'pais': 'ES', 'cnae': '4931',
    'cnae_descripcion': 'Transporte terrestre urbano', 'web': 'furgo.es', 'email': None,
    'vigente': True, 'ultima_publicacion': '2026-01-02',
}


class Respuesta:
    def __init__(self, estado, datos):
        self.status_code = estado
        self._datos = datos
        self.reason = 'X'

    def json(self):
        if self._datos is None:
            raise ValueError('sin JSON')
        return self._datos


@tagged('post_install', '-at_install')
class TestAutocompletado(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        parametros = cls.env['ir.config_parameter'].sudo()
        parametros.set_param(PARAM_URL, 'https://api.prueba/api/v2/')
        parametros.set_param(PARAM_CLAVE, 'zvk_prueba')
        parametros.set_param(PARAM_PREFIJO_VAT, '1')
        cls.Registro = cls.env['zv.empresa.registro']

    def test_name_search_crea_resultados_y_envia_clave(self):
        with patch(REQUESTS_GET, return_value=Respuesta(200, {'resultados': [FURGO]})) as get:
            resultado = self.Registro.name_search('furgo', limit=9)
        url = get.call_args.args[0]
        self.assertEqual(url, 'https://api.prueba/api/v2/buscar.php')
        self.assertEqual(get.call_args.kwargs['headers']['X-Api-Key'], 'zvk_prueba')
        self.assertEqual(get.call_args.kwargs['params'], {'q': 'furgo', 'limite': 7})
        self.assertEqual(len(resultado), 1)
        registro = self.Registro.browse(resultado[0][0])
        self.assertEqual(resultado[0][1], 'FURGO CEUTA SL · B05887054 · CEUTA')
        self.assertEqual(registro.provincia_iso, 'ES-CE')

    def test_name_search_texto_corto_no_llama(self):
        with patch(REQUESTS_GET) as get:
            self.assertEqual(self.Registro.name_search('fu'), [])
            self.assertEqual(self.Registro.name_search(''), [])
        get.assert_not_called()

    def test_name_search_admite_escritura_en_odoo18(self):
        # El enrutado de solo lectura de Odoo 18 mira el primer _readonly del MRO.
        self.assertIs(type(self.Registro).name_search._readonly, False)

    def test_errores_de_la_api(self):
        with patch(REQUESTS_GET, return_value=Respuesta(401, {'error': 'Clave de la API no válida'})):
            with self.assertRaisesRegex(UserError, 'rechazado la clave'):
                self.Registro.name_search('furgo')
        with patch(REQUESTS_GET, return_value=Respuesta(502, None)):
            with self.assertRaisesRegex(UserError, 'HTTP 502'):
                self.Registro.name_search('furgo')
        self.env['ir.config_parameter'].sudo().set_param(PARAM_CLAVE, '')
        with patch(REQUESTS_GET) as get, self.assertRaisesRegex(UserError, 'Falta la clave'):
            self.Registro.name_search('furgo')
        get.assert_not_called()

    def _elegir_furgo(self, form):
        with patch(REQUESTS_GET, return_value=Respuesta(200, {'resultados': [FURGO]})):
            ((registro_id, _etiqueta),) = self.Registro.name_search('furgo')
        form.zv_empresa_registro_id = self.Registro.browse(registro_id)

    def test_elegir_empresa_rellena_la_ficha(self):
        form = Form(self.env['res.partner'])
        form.name = 'provisional'
        self._elegir_furgo(form)
        self.assertFalse(form.zv_empresa_registro_id)
        partner = form.save()
        self.assertEqual(partner.name, 'FURGO CEUTA SL')
        self.assertEqual(partner.vat, 'ESB05887054')
        self.assertEqual(partner.street, 'C/ DUARTE, 4')
        self.assertEqual(partner.zip, '51001')
        self.assertEqual(partner.city, 'CEUTA')
        self.assertEqual(partner.country_id, self.env.ref('base.es'))
        self.assertEqual(partner.state_id.code, 'CE')
        self.assertTrue(partner.is_company)
        self.assertIn('furgo.es', partner.website)

    def test_nif_sin_prefijo(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM_PREFIJO_VAT, '0')
        form = Form(self.env['res.partner'])
        self._elegir_furgo(form)
        self.assertEqual(form.save().vat, 'B05887054')

    def test_aviso_si_el_nif_ya_existe(self):
        self.env['res.partner'].create({'name': 'Furgo antiguo', 'vat': 'ESB05887054', 'is_company': True})
        with patch(REQUESTS_GET, return_value=Respuesta(200, {'resultados': [FURGO]})):
            ((registro_id, _etiqueta),) = self.Registro.name_search('furgo')
        partner = self.env['res.partner'].new({'name': 'x'})
        partner.zv_empresa_registro_id = self.Registro.browse(registro_id)
        aviso = partner._onchange_zv_empresa_registro_id()
        self.assertIn('Furgo antiguo', aviso['warning']['message'])

    def test_completar_solo_rellena_lo_vacio(self):
        madrid = self.env['res.country.state'].search([('code', '=', 'M'), ('country_id.code', '=', 'ES')])
        con_datos = self.env['res.partner'].create({
            'name': 'Mi nombre', 'vat': 'ESB05887054', 'city': 'Mi ciudad', 'is_company': True,
        })
        otro_pais = self.env['res.partner'].create({
            'name': 'Con provincia', 'vat': 'B05887054', 'country_id': self.env.ref('base.es').id,
            'state_id': madrid.id, 'street': 'Calle', 'zip': '1', 'city': 'c', 'website': 'w.es',
        })
        sin_nif = self.env['res.partner'].create({'name': 'Sin NIF'})
        extranjero = self.env['res.partner'].create({'name': 'Francesa', 'vat': 'FR23334175221'})
        with patch(REQUESTS_GET, return_value=Respuesta(200, {'empresa': FURGO})) as get:
            accion = (con_datos | otro_pais | sin_nif | extranjero).action_zv_completar_registro()
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.kwargs['params'], {'nif': 'B05887054'})
        self.assertEqual(con_datos.name, 'Mi nombre')
        self.assertEqual(con_datos.city, 'Mi ciudad')
        self.assertEqual(con_datos.street, 'C/ DUARTE, 4')
        self.assertEqual(con_datos.state_id.code, 'CE')
        self.assertEqual(otro_pais.state_id, madrid)
        self.assertEqual(otro_pais.vat, 'B05887054')
        self.assertIn('1 contactos actualizados', accion['params']['message'])
        self.assertIn('1 ya tenían', accion['params']['message'])
        self.assertIn('2 sin NIF', accion['params']['message'])

    def test_completar_nif_desconocido(self):
        partner = self.env['res.partner'].create({'name': 'X', 'vat': 'ESB05887054'})
        with patch(REQUESTS_GET, return_value=Respuesta(404, {'error': 'No hay'})):
            accion = partner.action_zv_completar_registro()
        self.assertIn('1 sin datos', accion['params']['message'])
        self.assertEqual(accion['params']['type'], 'warning')

    def test_configuracion(self):
        asistente = self.env['zv.partner.autocomplete.config'].create({
            'url': ' https://otra/api/v2/ ', 'api_key': ' zvk_nueva ', 'prefijo_vat': False,
        })
        with patch(REQUESTS_GET, return_value=Respuesta(200, {'ok': True, 'cliente': 'odoo-x'})) as get:
            accion = asistente.action_probar()
        self.assertEqual(get.call_args.args[0], 'https://otra/api/v2/estado.php')
        self.assertIn('odoo-x', accion['params']['message'])
        parametros = self.env['ir.config_parameter'].sudo()
        self.assertEqual(parametros.get_param(PARAM_CLAVE), 'zvk_nueva')
        self.assertEqual(parametros.get_param(PARAM_PREFIJO_VAT), '0')
        nuevo = self.env['zv.partner.autocomplete.config'].create({'url': 'u'})
        self.assertEqual(self.env['zv.partner.autocomplete.config'].default_get(['url'])['url'], 'https://otra/api/v2')
        self.assertTrue(nuevo)

    def test_clave_y_url_del_servidor(self):
        parametros = self.env['ir.config_parameter'].sudo()
        api_empresas = self.env['zv.partner.autocomplete.api']
        servidor = {OPCION_CLAVE: 'zvk_servidor', OPCION_URL: 'https://servidor/api/v2'}
        with patch.dict(config.options, servidor):
            # La de la base manda.
            self.assertEqual(api_empresas._configuracion(), ('https://api.prueba/api/v2', 'zvk_prueba'))
            parametros.set_param(PARAM_CLAVE, False)
            parametros.set_param(PARAM_URL, False)
            self.assertEqual(api_empresas._configuracion(), ('https://servidor/api/v2', 'zvk_servidor'))
            origen = self.env['zv.partner.autocomplete.config'].default_get(['origen_clave'])['origen_clave']
            self.assertIn('común del servidor', origen)
        with patch.dict(config.options, {OPCION_CLAVE: '', OPCION_URL: ''}):
            self.assertEqual(api_empresas._configuracion(), (URL_DEFECTO, ''))
            origen = self.env['zv.partner.autocomplete.config'].default_get(['origen_clave'])['origen_clave']
            self.assertIn('Ninguna', origen)

    def test_vaciar_la_clave_vuelve_a_la_del_servidor(self):
        self.env['zv.partner.autocomplete.config'].create({'url': '', 'api_key': ''}).action_guardar()
        parametros = self.env['ir.config_parameter'].sudo()
        self.assertFalse(parametros.get_param(PARAM_CLAVE))
        self.assertFalse(parametros.get_param(PARAM_URL))
        with patch.dict(config.options, {OPCION_CLAVE: 'zvk_servidor'}), \
                patch(REQUESTS_GET, return_value=Respuesta(200, {'resultados': []})) as get:
            self.env['zv.empresa.registro'].name_search('furgo')
        self.assertEqual(get.call_args.kwargs['headers']['X-Api-Key'], 'zvk_servidor')
        self.assertEqual(get.call_args.args[0], URL_DEFECTO + '/buscar.php')
