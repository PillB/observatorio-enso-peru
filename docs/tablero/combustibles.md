# Precios de combustible por provincia

Un cuadro en el detalle de «Energía», entre la tabla de emergencias y «Para mirar». Se ve igual en `#/detalle/combustible`, en su ventana y, sin
cuenta, en `#/publico/combustible`. **Son precios: no dicen si hay combustible.** No conocemos una fuente pública de existencias por provincia.

![El cuadro en una computadora de 1366 px, con la lectura del 29 de diciembre](img/combustibles-computadora.webp)

En teléfono, cada provincia es una ficha: [captura](img/combustibles-telefono.webp).

## De dónde sale

OSINERGMIN publica [un Excel con el último precio que registró cada grifo](https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop).
Un flujo de n8n, en la computadora de un colega, lo baja, calcula las medianas y deja **un solo archivo**, `precios.json`, en la rama
`data-combustibles`. `observatory.yml` lo copia al sitio en cada publicación si cumple su contrato
([esquema](contrato/combustibles-precios.schema.json), [ejemplo](contrato/ejemplos/combustibles-precios.json) y `reglas_combustibles` en `contrato/validar.py`).

* **Frecuencia:** dos lecturas al día. Es un archivo de últimos precios, y más lecturas solo cargan el servicio.
* **Qué pide.** Dos pedidos GET seguidos con el nodo HTTP Request de n8n, sin navegador, sin cookies propias ni claves: esa página y el Excel que ella enlaza.
  El único encabezado explícito es `User-Agent: proyecto-datos-abiertos/1.0 (programa automatico)`, según el acuerdo del 30 de diciembre en #234. No incluye contacto, cuenta o URL personal; su configuración en el n8n externo se verifica antes de activar el envío.
  `Accept`, `Accept-Encoding`, `Connection` y `Host` son los del programa.
* **Si OSINERGMIN responde 403, el flujo se detiene.** No reintenta ni busca otra ruta; solo repite una vez si se corta la conexión y no hay respuesta. En la rama queda la última tabla, con sus fechas.
* **La rama guarda su historial.** Cada lectura es un commit con padre, sin forzar la rama: con un solo commit, el vigilante no sabría desde cuándo
  el sitio no recoge los precios.
* **Dos fechas a la vista:** hasta cuándo hay registros y cuándo se leyó el archivo. A las 48 horas de la más vieja, el cuadro dice «Atrasado».

## Qué se cuenta

* Un precio por grifo y combustible, de los registrados en los 30 días anteriores al último registro. Quedan fuera los que OSINERGMIN marca con
  `ULT_PRECIO_DIF_CERO` = NO y los precios que no son creíbles, por error de digitación o de unidad: diésel y gasolinas, menos de S/ 10 o más de 60; GLP, menos de 3 o
  más de 40; gas natural, menos de 0,80 o más de 10. Son los límites de `SOLES`, en `validar.py`: así, un solo precio mal escrito no hace rechazar todo el archivo. Cada lectura anota cuántos
  descarta. Si de un producto son 10 o más, y más del 5 %, la lectura falla y queda la tabla anterior; el vigilante lo avisa a las 48 horas.
* **Mediana**, para que un precio mal escrito no la mueva. «La mayoría cobra» va del percentil 10 al 90.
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
