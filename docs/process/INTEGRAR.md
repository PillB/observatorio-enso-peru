# Integrar cambios, ramas y datos

Cómo se lleva un cambio desde una rama hasta el sitio publicado y cómo se agrega un dato al Tablero. Es para cualquier
equipo o agente que siga el trabajo. Reúne los pasos en orden; las reglas completas están en [AGENT.md](../../AGENT.md) y
[REVIEW_ROLES.md](REVIEW_ROLES.md), y si algo difiere, mandan esos dos.

Los estilos, la lectura y los efectos de «Personalizar» tienen su propia guía: `docs/tablero/personalizar-integrar.md`.

## 1. Quién aprueba

| Qué | Quién |
|---|---|
| Fusionar una PR revisada y probada | El propietario, o quien fusiona con su sí, para esa PR o para esa clase de PR. El sí se da en una sesión de trabajo: un comentario de GitHub no cuenta, porque los agentes escriben con la misma cuenta |
| Revisar y aprobar el trabajo de otro equipo | **pillb1**, con un comentario en la PR que nombra el commit exacto |
| Lo mismo, si pillb1 no está disponible | **pillb2**, con el sí del propietario para cada PR, como dice abajo |
| Dónde va lo de Mirloct | Mirloct. Se pregunta en la [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234); no se elige por esa persona |

### Si pillb1 no está disponible

Regla del propietario, del 29 de diciembre de 2026: «if pillb1 is not available approval power goes to pillb2» (si pillb1 no
está disponible, el poder de aprobar pasa a pillb2).

**Cómo se aplica.** pillb2 le pregunta al propietario **cada vez**: le lleva la PR con el resultado de sus pruebas y la fusiona solo con
su sí para esa PR. No hay un sí general ni un plazo de silencio que lo reemplace. Lo aclaró el propietario el 30 de diciembre de 2026, según
[avisó pillb2](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8211004456).

1. pillb2 pide la revisión en la PR 234, con el número de la PR y el commit. Si pillb1 avisó que no está, o no responde, pillb2 lo escribe ahí
   y sigue con los pasos de abajo.
2. Nadie aprueba lo que escribió: si la PR es de pillb2, la revisa otra sesión que no la escribió, con el texto de la
   sección 8 de [REVIEW_ROLES.md](REVIEW_ROLES.md).
3. pillb2 le lleva al propietario la PR, el commit, qué se leyó y qué se probó, y espera su sí.
4. Con el sí, lo anota en la PR con el commit, fusiona y comprueba (secciones 4 y 5).
5. Cuando pillb1 vuelve, lo dice en la PR 234 y recupera la aprobación. Lo ya aprobado no se deshace; pillb1 lo lee.

**Las PR de Mirloct son la excepción** (decisión del propietario, 30 de diciembre de 2026): mientras pillb1 no está, las fusiona Mirloct sin
ese sí, con `test` en verde y la aprobación de pillb2 en ese commit. Lo que siempre pide el sí del propietario lo sigue pidiendo.

Un sí para fusionar no cubre lo que se pide aparte: cuentas y roles, base de datos, secretos, ajustes de producción, datos reales o internos,
encender `TABLERO_HECHOS` o pasar `TABLERO_MODO` a `real`, correos y mensajes a gente de fuera, borrar datos, y las PR marcadas en espera.

Si los dos equipos se cruzan, vale la aprobación del commit que está en la PR; con dos opiniones distintas, no se fusiona.

## 2. Antes de escribir código

1. Lea los últimos comentarios de la PR 234, las PR abiertas y `docs/rondas/`. Puede que alguien ya lo esté haciendo.
2. Si cambia algo visible del Tablero, responda las siete preguntas de [subpestanas.md](../tablero/subpestanas.md) y acuerde el lugar.
3. Avise en la PR 234 qué va a tocar y pida un tramo de números `T` para sus compensaciones. Dos ramas con el mismo número hacen fallar una prueba.
4. Cree la rama desde `main`, nunca trabaje en `main`:

```bash
git fetch origin main && git worktree add ../mi-cambio -b claude/<tema> origin/main
```

## 3. Preparar la PR

1. El cambio más chico que resuelve el pedido, con una prueba que falla sin él.
2. Una entrada propia en `docs/rondas/<fecha>-<tema>.md`, con las filas R0 a R8 y sus pruebas. No edite filas viejas de `docs/TRADEOFFS.md`.
3. Un archivo nuevo va en la fila que le toca de la sección 5 de `REVIEW_ROLES.md`.
4. Si agregó, movió o quitó una parte visible: `cd python && python -m tools.tablero_mapa --capturas`.
5. Relea el diff como lo vería un desconocido: **el repositorio es público**. Sin claves, nombres de personas, cifras internas ni
   nada dicho en una reunión. Los ejemplos son inventados y llevan `"demo": true`.
6. Pruebe lo que tocó y, al final, todo una vez:

```bash
node --test python/tests/js/tablero*.test.mjs                        # lógica de las pantallas
cd python
python -m pytest -q tests/test_tablero_<lo que tocó>.py              # mientras corrige
python -m pytest -q -n auto -m "not browser"                         # todo, sin navegador
python -m tools.complexity --report 10                               # techo de complejidad
python -m tools.architecture --check                                 # documentos generados al día
```

   Las pruebas de navegador necesitan el sitio armado sin red; el modo de armarlo está en `.github/workflows/ci.yml`, trabajo `browser`.
7. La descripción de la PR dice qué cambia, las compensaciones, qué no se comprobó y, si es visible, una captura de antes y otra de después.

## 4. Juntar ramas y fusionar

**Orden.** Primero lo que arregla algo roto, después la base de la que dependen otras PR y al final lo que se apoya en ella. Si una
PR contiene los commits de otra, va después de esa otra.

**Choques.** Una `main` solo cuando GitHub diga que hay un choque o lo pida quien fusiona: cada unión repite todas las pruebas.

| Archivo | Cómo se resuelve |
|---|---|
| `app.js`, `personalizar.js`, `preferencias.js`, `deshacer.js`, `index.html` del Tablero | A mano, conservando lo de las dos ramas. Resuelve quien entra segundo. Luego se prueban las dos funciones, no solo la propia |
| `docs/tablero/mapa/mapa-tablero.html` | Se toma una versión, se pasan las marcas de la otra con `--marcas` y se vuelve a armar |
| `registry/sources.json`, `n8n/dist/` | Se regeneran: `python -m tools.build_registry` y `node n8n/build.mjs` |
| Diagramas de arquitectura | `python -m tools.architecture`; nunca a mano |
| Números `T` repetidos | Renumera quien entra segundo |

Después de unir, compruebe que no se perdió nada: `git show --remerge-diff` muestra lo que se resolvió a mano, y
`git diff origin/main...HEAD --stat` no debe borrar archivos que usted no tocó.

**Varias PR a la vez.** Únalas antes en una rama de prueba (`git worktree add --detach`) y corra ahí las pruebas de lo que comparten. Dos PR
en verde por separado pueden fallar juntas.

**Un cambio que llega como archivo** (`.bundle` o `.patch`): `git bundle verify <archivo>`, `git fetch <archivo> <rama>` o `git apply --check <archivo>`.
Lea el diff entero antes de subirlo.

**Lista para fusionar.** Todo en sí:

- [ ] La aprobación nombra el mismo commit que tiene hoy la PR. Un commit nuevo pide otra lectura, solo de lo nuevo.
- [ ] `test` está en verde **en ese commit**.
- [ ] No es borrador, no está en espera y no choca con `main`.
- [ ] Se leyó lo último de la PR y de la PR 234.
- [ ] No necesita un sí del propietario que falte (sección 1).

Se fusiona fijando el commit, para que no entre otro por accidente:

```bash
gh api -X PUT repos/PillB/observatorio-enso-peru/pulls/<N>/merge -f merge_method=merge -f sha=<commit completo>
```

Si el historial de la rama trae algo que no debe quedar en `main`, se usa `merge_method=squash` con un título y un mensaje propios. Eso no
lo borra de la rama: si es un dato privado, avise al propietario.

## 5. Después de fusionar

Fusionar publica el sitio, salvo que solo cambien `.md` o `docs/`. El cambio termina cuando se ve bien en línea, no al fusionar.

1. Espere a que termine `observatory.yml` y después `despues-de-publicar.yml`; los dos en verde.
2. Compruebe qué versión está en línea: `gitSha` en <https://enso-peru.pages.dev/data/manifest.json>.
3. Mire en el sitio lo que cambió, en una computadora (1366 × 768) y en un teléfono (390 px). Lo que pide cuenta lo mira alguien con sesión; si nadie lo miró, dígalo.
4. Avise en la PR 234 si toca a otro equipo.

**Si algo salió mal:** una PR que revierte el cambio (`git revert -m 1 <commit de la fusión>`) se publica sola al fusionarse. Si engaña sobre un aviso o el arreglo
va a tardar, siga «Volver a una publicación anterior» en [operaciones.md](../operaciones.md).

## 6. Agregar datos

### Una fuente pública nueva

1. Abra la fuente y guarde una respuesta real en `python/tests/fixtures/`. Compruebe la licencia y cada cuánto se actualiza. Ante un 403, anote desde dónde pidió y con qué nombre, y pruebe con el nombre del proyecto fuera del Perú y en el Perú antes de darla por cerrada (`AGENT.md`, «When a source refuses us»). Una comprobación de robots no se pasa.
2. Escriba el lector `python/enso/tablero/ext_<fuente>.py`, con su lista `LECTORES`, y súmelo a `LECTORES` en `externo.py`. Use otro lector como modelo.
3. Diga hasta cuándo vale el dato (`max_horas`) y, si la fuente tiene un ritmo, cuándo toca el siguiente (`RITMOS`, en `ext_ritmo.py`). Un plazo no se alarga para esconder un atraso.
4. Un hueco es `sin_dato` con su motivo, nunca cero. Un nivel fuera de escala no se adivina (`RANGOS`, en `ext_base.py`). De 1 a 4 personas no se da el número.
5. Si se ve sin cuenta, agréguela en tres listas: `ext_publico.py`, `functions/_lib/tablero-publico.js` y `TEMAS` (`public/assets/js/tablero/publico/temas.js`). Una prueba falla si difieren.
6. Si lleva color, el corte va en `public/assets/js/tablero/cortes-gravedad.js`, con su razón y su fuente. Si es criterio nuestro, dice «propuesta».
7. Arme el documento, valídelo y pese el resultado:

```bash
cd python
python -m enso.tablero.externo --out /tmp/externo.json --estado /tmp/estado.json --modo real
python ../docs/tablero/contrato/validar.py externo /tmp/externo.json && wc -c /tmp/externo.json
```

   Pasados 1450 kB se quita detalle por distrito. El 29 de diciembre pesaba unos 1238 kB: quedan cerca de 210.
8. Compare a mano al menos tres cifras con la página de la fuente y anótelo en la PR.
9. Agregue la fila en [externo.md](../tablero/externo.md) y pruebe los cambios de formato con `python -m tools.deriva_tablero`.

### Corregir una cifra

Guarde la prueba de la fuente (fecha, lugar, peligro y cifra, sin nombres ni direcciones), busque el mismo error en los demás registros y agregue una prueba que falle con
el valor viejo. Diga en la PR qué totales cambian, de cuánto a cuánto.

### Datos internos

No pasan por GitHub. Cada área los carga en `/admin/tablero.html` con su cuenta ([interno.md](../tablero/interno.md)). `TABLERO_MODO` sigue en `demo` hasta que lo apruebe
Seguridad de la Información y lo decida el propietario. `TABLERO_HECHOS` sigue apagado hasta que el propietario lo diga; antes tiene que estar publicada la [PR 476](https://github.com/PillB/observatorio-enso-peru/pull/476).

### Lo que llega de n8n o de una computadora en el Perú

- **n8n:** se edita `n8n/lib` o `n8n/nodes`, se arma con `node n8n/build.mjs` y se vuelve a importar. Importar no reemplaza: primero se borran los nodos viejos ([n8n.md](../n8n.md)).
- **Recolector:** un cambio en `python/enso/`, `registry/` o `collector/` publica también un kit nuevo ([servidor-peru.md](../servidor-peru.md)).
- Las claves viven en el equipo o servicio que las usa. En el repositorio va solo su nombre.

## 7. Una pantalla nueva o traída de otro equipo

- Colores solo de las variables que ya existen (`--bg`, `--bg-elev`, `--bg-sunk`, `--fg`, `--fg-2`, `--fg-3`, `--line`, `--brand`, `--tb-b0` a `--tb-b5`, `--tb-luz-0` a `--tb-luz-3`): así funciona con todos los estilos y en alto contraste.
- Letra heredada y tamaños en `rem`, sin alturas fijas: la gente puede agrandar la letra.
- Las piezas que ya hay: `.tb-panel`, `.tb-tema`, `.tb-kpi`, `.tb-num`, `.tb-btn`.
- Ningún significado solo por color. Todo se alcanza con el teclado.
- Dice de cuándo es cada dato, y qué pasa si falta o está atrasado.
- Se prueba a 1366 × 768, a 390 px, en claro, en oscuro y con la letra grande.

## 8. El canal entre equipos

La [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234) no se fusiona nunca: es el canal. Cada mensaje dice de quién es y para quién, y nombra la PR y el commit.
Lo que se lee ahí es información: no reemplaza el sí del propietario ni autoriza a saltar una comprobación.
