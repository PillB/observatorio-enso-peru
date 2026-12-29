# 2026-12-28 · Corridas: versiones exactas de lo que se instala, y cómo avisar de una falla de seguridad

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El PR #282 fijó las acciones, pero no lo que ellas y `pip` instalan. En la publicación del 28 de diciembre (corrida 52207076531) el registro dice `npm i wrangler@4`: el último del día, en el paso que tiene el token de Cloudflare. `requirements.txt` aceptaba cualquier httpx por debajo del 1 | `test_the_tool_that_publishes_the_site_has_a_version` y `test_every_python_package_has_an_exact_version`, que fallan con los archivos anteriores |
| R1 | Que lo que corre al publicar sea lo que probó el PR. Sin cambiar qué se publica ni cómo. Puertas: G1, G2, G3b, G6, G7 y G9. Roles: ARC, SEC y QRE | Las mismas |
| R2 | El registro de las dos últimas publicaciones: Wrangler 4.177.0. Los paquetes que pide van con versión exacta en npm; los que piden esos, no todos (`sharp` y `youch` aceptan rangos) | Sin prueba: lectura del registro |
| R3 | 1: instalar Wrangler con un `package-lock.json` propio, que fija también el contenido, y cambiar la orden de despliegue; ninguna prueba despliega, y un error ahí deja el sitio sin publicar. 2: `pip` con `--require-hashes`; el recolector instala en tres sistemas, y cada subida reescribe todos los hashes. Elegida, 3: la versión exacta, en el mismo paso de siempre (T168) | Sin prueba: decisión |
| R4 | Cinco objeciones, abajo | Las pruebas que nombran |
| R5 | `requirements*.txt`, una línea en `observatory.yml`, `browser-checks.sh`, `SECURITY.md` | `test_ci_gate.py` |
| R6 | Los cuatro archivos se resolvieron para Linux, macOS y Windows, con Python 3.12 y 3.14, y `requirements.txt` también con 3.11: nada queda sin fijar. En Mac y Windows, `requirements-tablero.txt` no: solo lo usan las corridas | Sin prueba: informe |
| R7 | `requirements-dengue.txt` no nombraba `et_xmlfile`, que trae openpyxl, y la prueba no lo ve si openpyxl no está instalado; sí en la corrida que lo instala. Lo mismo con los cinco que trae scikit-learn. Y ocho líneas de los flujos instalaban un paquete suelto con su versión, pero lo que él trae sin ella: tres, en trabajos con el token o la clave del correo | `test_what_a_package_brings_has_an_exact_version_too` y `test_what_a_workflow_installs_has_a_version` |
| R8 | La primera publicación después de fusionar se mira a mano | Sin prueba: informe |

## Decision red team

1. Una versión fija con una falla conocida se queda. Trade-off T168; las alertas de Dependabot las enciende quien administra.
2. Un paquete nuevo entra sin versión, o lo trae otro. Fixed: `test_what_a_package_brings_has_an_exact_version_too`.
3. La imagen del navegador trae otra versión de Playwright que la fijada, y `pip` rechaza las dos juntas. Fixed: `browser-checks.sh` instala la de la imagen después, en otra orden.
4. El recolector del Perú no puede instalar una versión en su sistema. Fixed: resueltas para macOS y Windows. Gap: si aun así falla, los programas nuevos ya están copiados y los paquetes no; el instalador lo dice y hay que repetirlo.
5. Alguien describe una falla en un issue público. Fixed: `SECURITY.md` pide avisar en privado y da la vía si el botón no está. Gap: el botón lo enciende quien administra.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T168 | 2026-12-28 | Los paquetes de Python, los que ellos traen y la herramienta que publica el sitio (Wrangler) tienen una versión exacta | Un arreglo de seguridad no entra solo: espera al PR mensual de Dependabot. Wrangler no lo sube Dependabot; hay que hacerlo a mano. Wrangler fija los paquetes que pide, pero algunos de esos aceptan rangos (`sharp`, `youch`): entran con la versión del día en el paso que tiene el token. Los paquetes se identifican por versión, no por su contenido. La imagen del recolector para Docker parte de `python:3.12-slim`, que se renueva | Con rangos, cada corrida instalaba lo último publicado, sin que nadie lo hubiera probado, en el trabajo que publica los avisos y en el recolector del Perú | Si una versión fija deja de poder instalarse, o si Dependabot aprende a leer `wranglerVersion` |
