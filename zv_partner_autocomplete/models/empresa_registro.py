"""Resultados del buscador como registros temporales.

El campo de búsqueda de la ficha es un Many2one a este modelo: así se usa el
desplegable nativo de Odoo (igual en 16, 17 y 18) sin JavaScript propio.
name_search consulta la API y guarda cada resultado como registro transitorio;
al elegir uno, el onchange de res.partner copia sus datos.
"""

from odoo import api, fields, models

MINIMO_CARACTERES = 3
# El desplegable pide 8 (o 9) y muestra «Buscar más…» si recibe más: con 8 no
# aparece, y esa opción abriría una lista de registros temporales.
MAXIMO_RESULTADOS = 7


class ZvEmpresaRegistro(models.TransientModel):
    _name = 'zv.empresa.registro'
    _description = 'Empresa del Registro Mercantil'
    _order = 'id'

    name = fields.Char('Etiqueta', required=True)
    nombre = fields.Char()
    nif = fields.Char()
    domicilio = fields.Char()
    codigo_postal = fields.Char()
    localidad = fields.Char()
    provincia = fields.Char()
    provincia_iso = fields.Char()
    pais = fields.Char()
    cnae = fields.Char()
    cnae_descripcion = fields.Char()
    web = fields.Char()
    email = fields.Char()
    vigente = fields.Boolean()

    @api.model
    def _valores_desde_api(self, empresa):
        partes = [empresa.get('nombre'), empresa.get('nif'), empresa.get('localidad')]
        etiqueta = ' · '.join(p for p in partes if p)
        if not empresa.get('vigente', True):
            etiqueta += ' (de baja)'
        valores = {campo: empresa.get(campo) or False for campo in (
            'nombre', 'nif', 'domicilio', 'codigo_postal', 'localidad', 'provincia',
            'provincia_iso', 'pais', 'cnae', 'cnae_descripcion', 'web', 'email')}
        valores.update(name=etiqueta, vigente=bool(empresa.get('vigente', True)))
        return valores

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        texto = ' '.join((name or '').split())
        if len(texto) < MINIMO_CARACTERES:
            return []
        empresas = self.env['zv.partner.autocomplete.api'].buscar(texto, MAXIMO_RESULTADOS)
        registros = self.create([self._valores_desde_api(e) for e in empresas[:MAXIMO_RESULTADOS]])
        return [(r.id, r.name) for r in registros]

    # Odoo 18 atiende name_search con un cursor de solo lectura; este crea
    # registros, así que necesita uno de escritura. En 16 y 17 no tiene efecto.
    name_search._readonly = False

    def datos(self):
        """Datos de la empresa con las claves de la API."""
        self.ensure_one()
        return {
            'nombre': self.nombre, 'nif': self.nif, 'domicilio': self.domicilio,
            'codigo_postal': self.codigo_postal, 'localidad': self.localidad,
            'provincia': self.provincia, 'provincia_iso': self.provincia_iso,
            'pais': self.pais, 'web': self.web, 'email': self.email,
        }
