# Autocompletado de empresas (Registro Mercantil)

Módulo de Odoo que busca sociedades españolas por nombre o NIF en el servicio
de empresas de zvERP (datos del BORME y del Registro Mercantil) y rellena la
ficha del contacto.

El mismo código vale para **Odoo 16, 17 y 18**: no lleva JavaScript propio ni
vistas con `attrs` o `invisible="expresión"`, que cambiaron en la versión 17.
Solo depende de `base`. No tiene relación con `partner_autocomplete` (IAP) ni
con `partner_autocomplete_zvERP`, y puede convivir con ellos.

Probado con los tests del módulo y en el navegador sobre Odoo 16 y 18.

## Uso

- **Ficha de contacto**: bajo el nombre aparece *Buscar en el Registro
  Mercantil por nombre o NIF…*. Desde 3 caracteres muestra hasta 7 sociedades
  vigentes cuyo nombre empieza por el texto. Un NIF completo (`B12345678`,
  `ESB12345678`, `b-12.345.678`) da esa sociedad aunque esté de baja. Al elegir
  una se rellenan nombre, NIF, domicilio, código postal (si el registro lo
  trae), localidad, provincia, país, web y email, y el contacto pasa a
  *Empresa*. Si ya existe otro contacto con ese NIF, avisa.
- **Acción → Completar desde el Registro Mercantil** (lista o formulario de
  contactos): para cada contacto con NIF español rellena **solo los campos
  vacíos**. No cambia el nombre ni el NIF. Admite hasta 200 contactos cada vez.

## Configuración

La clave puede ser **común a todo el servidor** o **propia de cada base**; la
de la base manda.

- **Servidor** (`odoo.conf`, sección `[options]`): sirve a todas las bases que
  no tengan clave propia.

  ```ini
  zv_partner_autocomplete_api_key = zvk_…
  ; zv_partner_autocomplete_url = https://empresas.z3r3v3r.com/api/v2   (opcional)
  ```

  En los pools de Kubernetes (k18) llega como la variable
  `ODOO__zv_partner_autocomplete_api_key`, desde el Secret `empresas-api`.
  Nunca se guarda en la base ni se muestra en la interfaz.

- **Base**: *Ajustes → Autocompletado de empresas* (solo administradores).
  *Clave en uso* indica si se usa la de la base, la común o ninguna. Si se deja
  la clave vacía, vuelve a usarse la común.

| Campo | Parámetro del sistema | Si está vacío |
|---|---|---|
| URL de la API | `zv_partner_autocomplete.url` | la del servidor o `https://empresas.z3r3v3r.com/api/v2` |
| Clave de la API | `zv_partner_autocomplete.api_key` | la del servidor |
| Añadir «ES» al NIF | `zv_partner_autocomplete.prefijo_vat` | sí (`ESB12345678`) |

*Guardar y probar conexión* comprueba la clave contra el servicio.

Las claves se emiten con `api_claves_cli.php` en el servicio de empresas
(scrapeadorNG, `visor/README.md`).

## Instalación

```bash
odoo-bin -d BASE -i zv_partner_autocomplete --stop-after-init
```

Tests:

```bash
odoo-bin -d BASE_PRUEBAS -i zv_partner_autocomplete --test-enable \
    --test-tags /zv_partner_autocomplete --stop-after-init
```

## Cómo funciona

El campo de búsqueda es un Many2one no almacenado hacia
`zv.empresa.registro`, un modelo transitorio. Su `name_search` llama a la API
y guarda cada resultado como registro temporal, que Odoo borra solo. Así se usa
el desplegable nativo de Odoo en todas las versiones. Al elegir un resultado,
un onchange de `res.partner` copia los datos y vacía el campo.

En Odoo 18, `name_search` se atiende con un cursor de solo lectura; el del
módulo lleva `_readonly = False` porque crea registros.

En Odoo 18 el desplegable muestra siempre *Buscar más…* (no se puede quitar
desde la vista): abre un diálogo con los mismos resultados.

La provincia se asigna por su código ISO 3166-2 (`ES-C`, `ES-PM`…), que
calcula la API y coincide con el código de `res.country.state`.
