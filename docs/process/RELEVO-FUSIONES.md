# Relevo: cola de fusiones, para pillb2 y Mirloct

Va con [RELEVO.md](RELEVO.md), que dice cómo se toma un punto y todo lo demás que queda abierto.

Estado del 30 de diciembre de 2026, 12:05 PM de Lima. Es una foto: antes de cada fusión, vuelva a mirar el commit, sus pruebas y la PR 234.

**Desde entonces entraron #503, #459, #499 y #495.** El estado de las PR se sigue en [RELEVO.md](RELEVO.md), sección 3; aquí valen las reglas, los choques y los pasos.

## Cómo quedó `main`

- `main` está en `9f6042199` y es lo que está publicado: los archivos del sitio coinciden. No quedó ninguna fusión ni publicación a medias.
- La prueba completa del sitio en línea pasó sobre `27abd94f` (52778180236). La de `9f604219` (52792865755) sigue corriendo: **mírela primero.**
- La corrida `recolector-kit` de `9f604219` figura en rojo solo porque GitHub no dio una Mac a tiempo. El kit sí se publicó.

## Reglas que valen para toda la cola

1. **Orden: el primero que esté listo entra.** Listo es: commit final dicho en la PR, `test` en verde en ese commit, revisión de alguien que no lo escribió y ningún hallazgo grave sin atender. Si dos están listos a la vez, primero el que arregla algo que se ve mal en el sitio.
2. **Quién aprueba:** `docs/process/INTEGRAR.md`, sección 1. Con pillb1 ausente, pillb2 lleva las de pillb1 y pillb2 al propietario y fusiona con su sí para esa PR. Las de Mirloct las fusiona Mirloct, con `test` en verde y la aprobación de pillb2 en ese commit.
3. **Codex:** el propietario pidió que lea todas las PR abiertas. Leyó 486, 490 y 499 y se le acabó el cupo; podía seguir desde las 2:05 PM de Lima. Las demás no tienen esa lectura completa.
4. **Quien entra segundo une `main` en su rama.** No una `main` sin choque: cada unión repite unos 45 minutos de pruebas.
5. **Pocas subidas.** GitHub da unas 20 máquinas a la vez, compartidas con los otros repositorios de la cuenta. Cada subida nueva a una rama cancela sus pruebas y empieza de cero.

## En camino

| PR | De | Commit | Estado | Qué falta |
|---|---|---|---|---|
| [459](https://github.com/PillB/observatorio-enso-peru/pull/459) ríos en el mapa | Mirloct | `3d73fd337039c83649d1b0a72e8707d14a60c8fd` | Aprobada por pillb1 en ese commit | `browser` en verde y la lectura de Codex. **Va con squash** (abajo). Conviene que entre antes que 490, 496 y 502 |
| [499](https://github.com/PillB/observatorio-enso-peru/pull/499) «Personalizar» en otras pantallas | pillb1 | `8e6a23868b3a010ab7f661dc6caeed64253f5bec` | Corregidos los nueve hallazgos | `browser` y la lectura de Codex sobre ese commit. Antes que 496 |
| [490](https://github.com/PillB/observatorio-enso-peru/pull/490) opciones de «Personalizar» | pillb2 | `1cb0a9714ba82564cf7df1113088a36fc89a070a` | Corregidos los tres hallazgos; pillb1 aprobó este commit, a condición de que `test` termine en verde | `browser` y el sí del propietario |
| [503](https://github.com/PillB/observatorio-enso-peru/pull/503) arreglo de «Pedir datos» | pillb2 | `3782d7075902412f5f9039d958d36ccb0a29e746` | Leída por pillb1, sin aprobación todavía. Borrador | `browser`, Codex y aprobación. **Hasta que entre, nadie vincula `RELOJ` en Cloudflare:** en la base ya creada falta la tabla `actualizaciones` y contestaría 503 |
| [495](https://github.com/PillB/observatorio-enso-peru/pull/495) reportes de problemas, apagado | pillb2 | `4a36959df0c3c63e572d3a5cf597c9bd99cde9ae` | El propietario ya dijo sí, con el servidor apagado y los dos papeles. Comprobados los dos arreglos. Borrador | `browser`, Codex y aprobación de ese commit |
| [504](https://github.com/PillB/observatorio-enso-peru/pull/504) pruebas de navegador | pillb1 | `fc37d0380d57f50a95af3c4015a3af0236ee1b4a` | Recién abierta, sin revisión | `test` y una lectura. No cambia el sitio: puede ir con `[skip ci]` |
| [498](https://github.com/PillB/observatorio-enso-peru/pull/498) cuentas del radar | pillb1 | `d99d5dbd57e26a14c267cca48747ea71cda2678a` | `browser` llegó a 75 minutos por dos pruebas colgadas, no por fallas. Está corriendo otra vez | `browser` y una revisión: no encontramos ninguna |
| [502](https://github.com/PillB/observatorio-enso-peru/pull/502) cortes de luz en grande | Mirloct | todavía no hay commit final | La opción 1 tiene el sí del propietario. `76b903514` quedó sin efecto | Commit final, pruebas y revisión |
| [501](https://github.com/PillB/observatorio-enso-peru/pull/501) combustible por provincia | Mirloct | `758ab74f54313d5e4277d53571511b4fce938b4f` | En revisión | pillb1 aceptó que el flujo use el `User-Agent` del repositorio y se detenga ante un 403. Faltan esa primera lectura, el commit final, pruebas y revisión |
| [496](https://github.com/PillB/observatorio-enso-peru/pull/496) «Alimentos y combustibles» | Mirloct | `405eed241798c2f2ddeba33a245d8635b94f708c` | Borrador | Pruebas y revisión. Va después de 499 |
| [484](https://github.com/PillB/observatorio-enso-peru/pull/484) alertas de la SUTRAN | Mirloct | `ae6d1f1e766c6b76ddbad06f4f317263d337e6a7` | **No se aprueba así**, aunque `test` esté en verde, y choca con `main` | Solo listas bajadas a mano: los cuatro cambios están en la PR. No se rodea el bloqueo de una fuente |

### La 459 va con squash

Una sola fusión, con este título y sin copiar la descripción ni la lista de commits:

```bash
gh api -X PUT repos/PillB/observatorio-enso-peru/pulls/459/merge -f merge_method=squash \
  -f sha=3d73fd337039c83649d1b0a72e8707d14a60c8fd \
  -f commit_title='feat(tablero): ríos y quebradas del IGN en el mapa, apagados al inicio (#459)' \
  -f commit_message='Aprobada en 3d73fd33.'
```

### Choques, medidos hoy con `git merge-tree`

Solo 484 choca con `main`. Entre ellas:

| Si ya entró | Tiene que unir `main` | Dónde |
|---|---|---|
| 459, 490, 496 o 502 | Las otras de ese grupo | `docs/tablero/mapa/mapa-tablero.html`, que se genera: `cd python && python -m tools.tablero_mapa --capturas` |
| 499 | 496 | `app.js` y `publico.js`, a mano |
| 501 | 484 | `pantalla1.js` y `publico/temas.js`, además de su choque con `main` |

Que no choquen no dice que funcionen juntas. 490 y 499 tocan las mismas pantallas: pruébelas unidas antes de la segunda.

## No se fusionan sin el sí expreso del propietario

[406](https://github.com/PillB/observatorio-enso-peru/pull/406) (decidió seguir con el modelo de hoy), [65](https://github.com/PillB/observatorio-enso-peru/pull/65), [72](https://github.com/PillB/observatorio-enso-peru/pull/72), [294](https://github.com/PillB/observatorio-enso-peru/pull/294), [304](https://github.com/PillB/observatorio-enso-peru/pull/304), [307](https://github.com/PillB/observatorio-enso-peru/pull/307), [309](https://github.com/PillB/observatorio-enso-peru/pull/309) y [323](https://github.com/PillB/observatorio-enso-peru/pull/323). La [234](https://github.com/PillB/observatorio-enso-peru/pull/234) es el canal y no se fusiona nunca. `TABLERO_HECHOS` sigue apagado. Ningún otro estilo pasa a ser el de todos.

## Los pasos de una fusión

1. Lea lo último de la PR y de la 234, y mire `main`: que no haya una publicación a medias.
2. Compruebe que el commit aprobado es el de hoy y que `test` está en verde en él. `test` es el único control obligatorio; una `install (macos-latest)` cancelada no cuenta.
3. Únala con `main` en una copia aparte y corra lo que no necesita navegador:

   ```bash
   node --test python/tests/js/*.test.mjs
   cd python
   env -u GITHUB_TOKEN -u GH_TOKEN python -m pytest -q -n auto -m "not browser" tests/test_tablero_*.py \
     tests/test_infraestructura.py tests/test_review_roles.py tests/test_ci_gate.py
   python -m tools.tablero_mapa --check && python -m tools.architecture --check
   git grep -hoE "^\| T[0-9]+ " -- ../docs | sort | uniq -d     # tiene que salir vacío
   ```

   Con `GITHUB_TOKEN` puesto, dos pruebas de `test_relay.py` fallan porque preguntan al repositorio de verdad.
4. Fusione fijando el commit completo. Si van varias seguidas, ponga `[skip ci]` en el título de todas menos la última: así se publica una sola vez.
5. No fusione otra mientras una publicación esté en marcha, salvo que sea urgente. Una nueva solo reemplaza a la que espera turno, no a la que ya corre.

## Cómo se comprueba que el sitio es igual a `main`

1. Espere a que termine `observatory` (de 8 a 20 minutos) y un minuto más.
2. Compare cada `.js`, `.css` y `.html` de `public/assets` y `public/tablero` en `main` con lo que devuelve el sitio. **Solo debe diferir `assets/js/content.js`**, que se arma al publicar. Hoy: 187 iguales y ese distinto.
3. Abra en un navegador lo que cambió, a 1366 × 768 y a 390 px. Nosotros no pudimos entrar con cuenta: lo que pide sesión lo tiene que mirar alguien que la tenga.
4. Espere a `despues-de-publicar`, que corre todas las pruebas sobre lo publicado y abre una incidencia si falla.
5. Si cambió un lector del Tablero, pida una lectura y mire en el trabajo `externo` cuántas fuentes respondieron y el peso, que no debe pasar de 1450 kB:
   `gh api -X POST repos/PillB/observatorio-enso-peru/actions/workflows/tablero.yml/dispatches -f ref=main`

## Las pruebas de navegador, y por qué tardan

- Tardan de 43 a 64 minutos; el plazo era de 75. En una corrida de ejemplo, 2542 casos sumaron 188 minutos de trabajo entre cuatro procesos. Lo que más pesa: `test_tablero_personal` (26), `test_tour` (25), `test_tablero_estilos` (24), `test_tablero_lectura` (15) y `test_tablero_anchos` (15).
- **Hecho, en la 504:** la espera después de cada carga ya no gasta medio segundo fijo. En una muestra ahorró un 8 %. También sube el plazo a 90 minutos.
- **Lo más útil que falta: dos pruebas que a veces se cuelgan.** En la 498 agotaron el plazo `test_mapa_y_noticias.py::test_ningun_enlace_abre_un_archivo_de_datos_sin_decirlo[nuevo]` y `test_uso.py::test_every_tour_reaches_its_sections_in_version_b[escritorio-oscuro-boletin]`. La primera ya había fallado de a ratos. No conocemos la causa. La 504 **no** lo arregla: con una prueba colgada, solo se esperaría más. Empiece por el registro de esa corrida, que guarda dónde estaba cada proceso cada 120 segundos.
- Probado sin ganancia: mantener abiertas las conexiones del servidor de prueba. No reparta `browser` en varias máquinas: `test_ci_gate.py` lo impide a propósito, porque las máquinas son lo que falta.
- **No se omite, se afloja ni se pone en cuarentena ninguna prueba** para llegar a verde. Se vuelve a correr una vez solo lo que falló, y si repite se busca la causa.

## Otras cosas abiertas

- Incidencias de datos: 489 (las tormentas aciertan menos que lo habitual), 395 y 384 (flujos viejos en n8n), 388 y 305 (fuentes caídas), 357 (títulos del COEN sin leer), 302 (catálogo de desastres por revisar).
- `test_tablero_integracion.py` da 2 errores solo donde están instalados numpy y eccodes; GitHub la omite. `registros/lote` contesta 400 a un `registro_externo`: «No puede empezar después de la hora del dato».
- El contraste de `time.tb-hora` falló de a ratos en dos estilos. La 493 le dio margen, pero la causa no está probada.
