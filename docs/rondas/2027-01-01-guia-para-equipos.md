# 2027-01-01 · Guía para trabajar y montar cada pieza

**Pedido.** Que el equipo de Mirloct pueda trabajar igual: terminal, Cloud Shell, Cloudflare, bases D1, claves, GitHub y n8n, y cómo se conecta cada pieza con el sitio y con las demás.

**Lo que se halló.** Cada pieza tenía sus pasos, en catorce páginas. Faltaba una que dijera en qué orden leerlas, con qué clave habla cada pieza con otra, y cómo se reparte el trabajo entre el agente y la persona.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron las páginas que ya había y las últimas indicaciones de la PR 234. Falla parecida: listas de secretos escritas a mano que se quedan atrás | `test_infraestructura.py` |
| R1 | Meta: una sola página, sin repetir los pasos largos, con cada clave en su lugar | `test_guia_equipos.py` |
| R2 | Se abrieron las páginas de GitHub, Cloudflare y Google sobre tokens de colaboradores, secretos de Pages y límites de Cloud Shell. Están enlazadas en la guía | Sin prueba: son fuentes |
| R3 | Tres rutas, abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, abajo | `test_guia_equipos.py` |
| R5 | `docs/guia-equipos.md`, su enlace en el README y la prueba | `test_guia_equipos.py` |
| R6 | Se corrieron el servidor local, la ingesta con su clave y `wrangler pages dev` con una D1 local. Con un nombre, un ancla, una versión y un correo cambiados a propósito, la prueba falla | `test_guia_equipos.py` |
| R7 | Si una función o un flujo pide una clave nueva, o cambia la versión de Wrangler, la prueba falla y dice cuál | `test_guia_equipos.py` |
| R8 | Informe en la PR. Sin probar: las órdenes en Windows y las que cambian producción | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no, o por qué sí |
|---|---|
| Solo un comentario en la PR 234 | Se pierde entre cientos y nadie lo corrige cuando cambia el código |
| Copiar todos los pasos en una página | Quedarían dos versiones de cada instalación, y una se atrasa |
| **Una página que conecta y enlaza** | Lo repetido son los nombres de las claves, y eso lo compara una prueba con el código |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. Una clave nueva no aparece en la guía | Fixed: `test_la_guia_dice_donde_va_cada_clave_que_leen_las_funciones` |
| 2. Alguien instala por segunda vez un programa que ya corre en Google | Fixed: la guía dice que uno solo de cada uno, y cuándo no usar `--nuevo` |
| 3. Alguien entiende que puede cambiar producción por su cuenta | Fixed: la sección 2 dice qué pide el sí de la persona a cargo |
| 4. Se cuela un valor o un correo | Fixed: `test_la_guia_no_trae_claves_ni_correos` |
| 5. Un título cambia y el enlace lleva al principio de la página | Fixed: `test_cada_enlace_de_la_guia_lleva_a_un_titulo_que_existe` |
