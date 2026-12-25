# El mapa del Tablero

[`mapa-tablero.html`](mapa-tablero.html) muestra cada pantalla del Tablero, cómo se llega de una a otra y qué cabe en cada parte. Sirve para señalar **dónde** va algo antes de programarlo. Es un solo archivo, se abre con doble clic y no necesita conexión.

GitHub no lo muestra dibujado: hay que descargarlo con el botón «Download raw file» y abrirlo en el navegador.

## Si vas a marcar dónde quieres trabajar

1. En **Mapa**, toca una parte para verla en su pantalla. O toca uno de tus bloques y después el lugar donde va.
2. Di qué quieres ahí: poner, cambiar, reemplazar, quitar o preguntar. Descríbelo con tus palabras y, si ayuda, dibuja el recuadro que ocuparía.
3. En **Mis marcas**, responde las preguntas que puedas.
4. Dáselo a tu agente de una de estas dos formas:
   - **Copiar para mi agente**, y pégalo en la conversación.
   - **Guardar con mis marcas**, y entrégale el archivo que se descarga.

Un bloque puede ir en varios lugares. Si ninguno sirve, marca «Un lugar nuevo» y descríbelo. Lo que marcas queda también en tu navegador, así que puedes cerrar y seguir después.

El repositorio es público: no escribas nombres de personas ni cifras internas.

## Si eres el agente

**Al empezar cada ronda que cambie algo visible**, entrega a tu persona el HTML de `docs/`, pídele que marque dónde quiere trabajar y espera a que te lo devuelva. Después:

```bash
cd python
python -m tools.tablero_mapa --marcas <archivo>    # el HTML guardado, o un .txt con lo que pegó
```

La herramienta revisa las marcas, las pasa a la copia de `docs/` e imprime el resumen. Repítele ese resumen a tu persona en una frase por marca y **espera su sí** antes de programar. Si una marca es vaga o no responde las [preguntas de antes de programar](../subpestanas.md), pregunta; no completes tú lo que falta.

**En cada PR que cambie algo visible**, incluye el mapa actualizado y el resumen:

```bash
python -m tools.tablero_mapa --hecha m1,m3 --pr 260   # lo que este PR ya resuelve
python -m tools.tablero_mapa --resumen                # el texto para la descripción del PR
```

Solo hace falta Python y Node, sin instalar nada. No leas el HTML entero ni lo edites a mano: pesa unos 360 KB y lo arma la herramienta. Si dos ramas lo cambiaron a la vez, quédate con una versión, vuelve a pasar las marcas de la otra con `--marcas` y deja que la herramienta lo escriba. `--marcas` reemplaza las que había: si las dos ramas marcaron cosas distintas, junta antes las dos listas en un solo JSON.

Una marca dice qué quiere una persona. No es un acuerdo entre los dos equipos: el lugar se acuerda en el canal, como dice [AGENT.md](../../../AGENT.md).

## Si cambiaste el Tablero

Las pantallas del mapa son copias hechas con [datos inventados](../../../python/tools/tablero_mapa_ejemplo.py). Hay que volver a copiarlas cuando se agrega, se mueve o se quita una parte. Una prueba lo avisa: compara los lugares del mapa con los del código y con las pantallas abiertas en un navegador.

```bash
cd python
pip install -r requirements-dev.txt                # Playwright
python -m tools.tablero_mapa --capturas            # un minuto; conserva las marcas
```

Si solo cambia un texto o un color, el mapa sigue sirviendo y ninguna prueba lo exige. Actualízalo cuando la diferencia pueda confundir.

| Archivo | Qué tiene |
|---|---|
| `fuente/lugares.json` | Cada lugar: cómo se llama, qué cabe, quién lo dibuja y su selector. También los bloques de la propuesta y las preguntas |
| `fuente/nuevo.html`, `fuente/copia.css` | La maqueta de los lugares que no existen y lo que necesita cada copia para verse quieta |
| `fuente/logica.mjs` | Las reglas de las marcas. Las usan la página, la herramienta y las pruebas |
| `fuente/mapa.js`, `fuente/mapa.css`, `fuente/plantilla.html` | La página |
| `fuente/captura.js`, `python/tools/tablero_mapa_capturas.py` | Cómo se copia una pantalla |

Tras cambiar algo de `fuente/`: `python -m tools.tablero_mapa`. Si cambió un selector o `nuevo.html`, con `--capturas`.

**La vista de un PR abierto** aparece como «propuesta, sin lugar todavía». Se copia desde otra carpeta del repositorio, y se quita cuando ya tiene su sitio:

```bash
git worktree add ../propuesta origin/<rama>
python -m tools.tablero_mapa --propuesta ../../propuesta
python -m tools.tablero_mapa --sin-propuesta
```

Qué PR es, en qué dirección se abre y cuáles son sus bloques se dice en `propuesta` y `bloques`, en `lugares.json`.
