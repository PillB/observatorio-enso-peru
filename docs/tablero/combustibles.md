# Precios de combustible por provincia

Un cuadro en el detalle de «Energía», entre la tabla de emergencias y «Para mirar». Se ve igual en `#/detalle/combustible`, en su ventana y, sin
cuenta, en `#/publico/combustible`. **Son precios: no dicen si hay combustible.** No conocemos una fuente pública de existencias por provincia.

![El cuadro en una computadora de 1366 px, con la lectura del 29 de diciembre](img/combustibles-computadora.webp)

En teléfono, cada provincia es una ficha: [captura](img/combustibles-telefono.webp).

## De dónde sale

OSINERGMIN publica [un Excel con el último precio que registró cada grifo](https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop).
Un flujo de n8n, en la computadora de un colega, lo baja, calcula las medianas y deja **un solo archivo**, `precios.json`, en la rama
`data-combustibles`. El script de abajo deja ahí también [las cuentas de GLP de cada noche](#las-cuentas-de-glp-de-cada-noche). La misma cuenta la hace [`scripts/combustibles-precios.sh`](../../scripts/combustibles-precios.sh) en cualquier máquina
con Python 3.11: baja la página, el Excel que ella enlaza, valida el contrato y deja un commit con padre, sin forzar la rama. GitHub Actions
no baja ese Excel. `observatory.yml` lo copia al sitio en cada publicación si cumple su contrato
([esquema](contrato/combustibles-precios.schema.json), [ejemplo](contrato/ejemplos/combustibles-precios.json) y `reglas_combustibles` en `contrato/validar.py`).

El reloj de la celda no trae zona. Se estampa como UTC, igual que la lectura del 31 de diciembre a las 09:00:06Z. Si ese reloj era el de Lima,
el archivo se ve cinco horas más viejo y «Atrasado» puede salir cinco horas antes. No se le suman: un precio de la mañana quedaría después de
una bajada hecha al mediodía UTC y el contrato lo rechazaría. `PRODUCTO_ACTIVO` = NO no se excluye: la regla escrita no lo dice (el 31 de diciembre eran 16 filas).

* **Frecuencia:** dos lecturas al día. Es un archivo de últimos precios, y más lecturas solo cargan el servicio.
* **Qué pide.** Dos pedidos GET seguidos con el nodo HTTP Request de n8n, sin navegador, sin cookies propias ni claves: esa página y el Excel que ella enlaza.
  El único encabezado que se le pone es `User-Agent: proyecto-datos-abiertos/1.0 (programa automatico)`, acordado entre los dos equipos el 30 de diciembre: sin cuenta, contacto ni dirección.
  `Accept`, `Accept-Encoding`, `Connection` y `Host` son los del programa.
* **Si OSINERGMIN responde 403, el flujo se detiene.** No reintenta ni busca otra ruta; solo repite una vez si se corta la conexión y no hay respuesta. En la rama queda la última tabla, con sus fechas.
* **La rama guarda su historial.** Cada lectura es un commit con padre, sin forzar la rama: con un solo commit, el vigilante no sabría desde cuándo
  el sitio no recoge los precios.
* **Dos fechas a la vista:** hasta cuándo hay registros y cuándo se leyó el archivo. A las 48 horas de la más vieja, el cuadro dice «Atrasado».

## Qué se cuenta

* Un precio por grifo y combustible, de los registrados en los 30 días anteriores al último registro. Quedan fuera los que OSINERGMIN marca con
  `ULT_PRECIO_DIF_CERO` = NO y los precios que no son creíbles, por error de digitación o de unidad: diésel y gasolinas, menos de S/ 10 o más de 60; GLP, menos de 3 o
  más de 40; gas natural, menos de 0,80 o más de 10. Son los límites de `SOLES`, en `validar.py`: así, un solo precio mal escrito no hace rechazar todo el archivo. Cada lectura anota cuántos
  descarta. Si de un producto son 10 o más, y más del 5 %, la lectura falla y queda la tabla anterior; el vigilante lo avisa a las 48 horas. Los marcados NO no entran en ese 5 %.
  Si un grifo declara dos grados a la misma hora, queda uno: el gasohol antes que la gasolina, y en diésel el B5 S-50, luego el diésel 2 S-50, luego el B5 UV y al final el diésel 2 UV.
  Dos precios del mismo grado a la misma hora detienen la lectura. No se promedian.
* **Mediana**, para que un precio mal escrito no la mueva. Con un número par de grifos es el promedio de los dos precios del medio, como el
  [manual del NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm), redondeado al céntimo con half-up (el 5 siempre sube):
  S/ 10,10 y 10,11 dan 10,11, no 10,10. No es el redondeo del banquero. «La mayoría cobra» va del percentil 10 al 90.
* Gasolina regular y premium juntan gasolina y gasohol. Diésel, gasolinas y GLP van por galón; el gas natural vehicular, por metro cúbico.
* La gasolina 84 no va: solo siete provincias la registran.

| Grifos en la provincia | Qué se publica |
|---|---|
| 11 o más | Mediana, percentiles 10 y 90 y cuántos grifos |
| 5 a 10 | Mediana y cuántos grifos. En la tabla dice «Sin rango» |
| 2 a 4 | Lo mismo, en una lista aparte |
| 1 | Que hay uno, **sin precio**. El archivo público tampoco lo trae, y la lista va por orden alfabético para que su lugar no lo insinúe |

**Cómo se saca cada percentil.** Se toma un precio de la lista ordenada, sin interpolar: con n grifos y contando desde 0, el del lugar
⌊0,1·(n−1)⌋ y el del lugar ⌊0,9·(n−1)+0,5⌋. Hasta con 10 grifos, el primero es el más barato. Por eso el mínimo es 11.

El archivo no lleva RUC, razón social, dirección ni código de ningún grifo: el esquema rechaza cualquier campo que no conoce.

## Si algo falla

El vigilante (`watchdog.yml`, cada 6 horas) abre «Los precios de combustible no se renuevan» si los de la rama pasan de 48 horas o si el sitio lleva
más de 30 sin recogerlos, que es lo que pasa cuando el contrato los rechaza. Se cierra solo.

| Qué pasa | Qué se ve | Qué hacer |
|---|---|---|
| No existe la rama, o no se pudo bajar | «Sin dato de precios», nunca un cero | Ver el aviso del paso `Fetch the fuel prices` |
| `precios.json` no cumple su contrato | Lo mismo. La corrida dice qué regla falló | Corregir el flujo. No se afloja la regla sin ver el Excel |
| El flujo no corre, o la fuente no cambia | «Atrasado», con las dos fechas y los últimos precios | Encender la computadora o revisar el flujo |

## Las cuentas de GLP de cada noche

El Excel trae solo el **último** registro de cada grifo: cada precio nuevo borra la fecha del anterior. El 1 de enero de 2027 quisimos saber qué grifos
con GLP vehicular habían callado el 30 y el 31 de diciembre, y ya no se podía. Desde entonces el mismo script cuenta, del archivo que ya bajó y **sin otro
pedido a OSINERGMIN**, hace cuántos días registró cada grifo, por provincia. Lo guarda en `glp-noche.json`, en la rama `data-combustibles`.

**No es una señal ni una cuenta oficial.** No sale en el sitio y no entra en la regla del GLP. Es un respaldo para rehacer un día perdido.

* **Solo cuentas.** Once números por provincia: cuántos registraron después de ese día, ese día, 1 a 7 días antes, 8 a 29, y 30 o más. Con menos de 12 grifos la
  provincia va solo en el total del país. Ningún nombre, RUC, dirección ni código de grifo cabe en el archivo: cualquier otra forma se rechaza al leer y al escribir.
* **A qué hora.** Lo mejor es **0:20 de Lima**. El archivo se rehace cada hora en punto, según las cuatro lecturas que tenemos. A esa hora trae el día anterior casi entero, y
  casi nadie registró todavía el nuevo. Es mover la lectura de la noche, no sumar otra. Si hay varias copias de una noche queda la más cercana a la medianoche.
* **Qué dice una copia de esa hora:** cuántos grifos no registraron ese día, y cuántos llevan dos, tres o más días sin hacerlo. Es el número exacto de esa foto.
* **Qué no dice.** Cuáles son los grifos *habituales*, que es lo que usa la regla: para eso hay que seguir a cada grifo 28 días, y eso no se guarda. Por qué callaron. Ni
  el número exacto de un día si la copia es de la mañana: quien ya registró borró la fecha de ayer, y queda un rango.
* **Enero de 2027 se juzga a ciegas.** Hasta el 15 de febrero de 2027 las copias esperan en la máquina que las hizo, sin subir, y la pantalla solo dice el total del país.
* **Cuánto guarda:** 400 noches. Menos de 2 MB.

**Las corre solas el equipo del Perú**, a las 0:20 de Lima (`tools/collector_noche.py`), desde que se instala esta versión del recolector en una Mac o en Linux; en Windows
ese disparo no existe todavía. Baja el Excel una vez por noche y no insiste. Si dormía, corre al despertar, hasta el mediodía. Si OSINERGMIN se lo niega descansa siete días.
También salen cada vez que alguien ejecuta `scripts/combustibles-precios.sh`: si coinciden, queda la copia más cercana a la medianoche. El flujo de n8n del colega hace su
propia cuenta de precios y no hace esta. En el equipo, `collector_service --estado` dice cómo fue la última noche.

Para estimar un día: `cd python && python3 -m tools.combustibles_noche --rehace 2027-03-05`. Por provincia da el mínimo, el máximo y cuántos grifos registraron en los
últimos 30 días, con `"estimado": true`. Si falta esa noche usa una de las tres siguientes, y el rango se ensancha. `"completo": false` avisa que al día le faltaban horas.

### Si las cuentas de la noche fallan

Los precios siguen igual: el script lo dice y continúa. El vigilante (`watchdog.yml`) abre «Las cuentas de GLP de cada noche no se guardan» a las 72 horas de la última noche,
o si el archivo está dañado o desapareció, y lo cierra solo.

| Qué pasa | Qué hace el programa | Qué hacer |
|---|---|---|
| El Excel está vacío, cortado, cambió de columnas o trae muchos grifos menos | No guarda esa noche y dice por qué. Nunca es un cero | Mirar el motivo. No se afloja el límite sin ver el Excel |
| No hay red, o la rama no se deja escribir | La noche espera en `~/.local/state/observatorio-enso/glp-noche` y va con la siguiente | Nada. Para no esperar: `cd python && python3 -m tools.combustibles_noche` |
| El total de grifos salta más de 20 % de una noche a otra | La noche espera. Si el número nuevo sigue más de siete días, se acepta solo y entran las que esperaban | Mirar si OSINERGMIN cambió el archivo |
| `glp-noche.json` está dañado, o alguien lo borró | No lo pisa ni empieza de cero. Las noches esperan | La vuelta atrás, abajo |
| El equipo del Perú no debe pedirlo más | Con `{"activo": true, "equipo": false}` en `config/glp-noche.json` no pide nada desde esa noche, sin tocar el equipo. El script sigue | Al volver a `true` continúa |
| Hay que apagarlas | Con `{"activo": false}` en `config/glp-noche.json` no cuenta ni avisa. Lo guardado queda y los precios siguen | Al volver a `true` continúa |

La vuelta atrás, con `BUENO` en lugar del último commit que lo tenía sano (`git log origin/data-combustibles -- glp-noche.json`):

```bash
git fetch origin data-combustibles && git checkout --detach FETCH_HEAD
git checkout BUENO -- glp-noche.json && git commit -m "vuelve la última copia buena" && git push origin HEAD:data-combustibles
git checkout main && cd python && python3 -m tools.combustibles_noche
```
