# Formato de una ficha para la página de umbrales

Se puede pegar en el PR 234: no contiene nada privado.

Entregar **un solo JSON**: `{"esquema":"revision-umbrales/1","hecho":"AAAA-MM-DD","kpis":[ ...fichas ]}`, solo con las fichas nuevas, y el código que arma sus series. Ejemplos completos: en la [página de umbrales](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-jo4znn/docs/tablero/auditoria/umbrales-del-semaforo.html), dentro de `window.DATOS`, las fichas `precio-papa` (semanal) y `mercado-total` (diaria). Esa copia es del 29 de diciembre al mediodía y todavía no trae `exactitud` ni `evid`: aquí se explican.

## Campos obligatorios

| Campo | Qué va |
|---|---|
| `id` | minúsculas y guiones, único y definitivo |
| `tema` | `alimentario` |
| `nombre`, `que` | el título, y una frase con lo que cuenta |
| `unidad` | en plural; `%` y `°C` se tratan aparte |
| `cada` | `dia`, `semana` o `mes` |
| `peor` | `sube` o `baja`: hacia dónde empeora |
| `fuente`, `url`, `nota` | quién lo publica, enlace directo y lo que puede engañar |
| `puntos` | `[["AAAA-MM-DD", número o null], ...]`, en orden y sin repetir fechas. Por semana, la fecha es el día en que empieza; por mes, el día 1. Un hueco es `null`, nunca 0 |
| `incompletos` | cuántos puntos del final todavía pueden cambiar; 0 si ninguno |
| `lugares` | `{"01": [puntos], ...}` por código de departamento, o `{}` |
| `suma` | `true` solo si sumar los puntos tiene sentido (personas nuevas sí; precios o existencias no) |
| `tasa` | `true` solo si va por cada 100 mil personas; entonces pide `poblacion` (ver `dengue-se`) |
| `habiles` | `true` si solo hay dato en días hábiles |
| `donde`, `escala`, `alcance`, `leido` | lugar que cubre, qué mide el número, qué deja fuera y fecha de lectura |
| `dano` | `{tipo, texto, discutir, enlace}`; `tipo`: `contrastado`, `parcial`, `directo` o `sin` |
| `corte` | ver abajo |
| `enlaces` | `[["texto","https://..."]]` que sustentan el corte, o `[]` |
| `evid` | `{"c": [], "p": ["paso para llegar a la cifra", ...]}`; las capturas van aparte, con su URL y su hora |
| `exactitud` | `{tipo, porque, partes}`; ver abajo |

## Corte

`{"rojo":[...],"ambar":[...],"mejora":[...],"minimo":0,"sustento":"nuestro","porque":"...","estado":"propuesta","de":"Propuesta inicial"}`

- Cada color es una lista de reglas y basta una. Cada regla es una lista de condiciones y se cumplen todas: `[[{"mira":"crece-4","desde":50},{"mira":"anual","desde":50}]]`.
- Cada condición lleva `desde` o `hasta`, uno solo.
- `mira`: `valor` siempre; `tasa` si `tasa`; `crece-1` y `crece-2` si no es `%`, `°C` ni mensual; `crece-4` y `anual` si no es `%` ni `°C`; `acumulado` si `suma`.
- `sustento`: `oficial`, `publicado` o `nuestro`. Todos entran como `propuesta`: deciden los expertos.

## Exacto, aproximado o estimado

La primera pregunta que responda «sí» decide:

1. ¿Alguna parte necesaria sale de un pronóstico, un modelo, una muestra o un supuesto? `estimado`.
2. ¿Falta contar algo, puede cambiar todavía o no se sabe cómo se recogió? `aproximado`.
3. Si nada de eso, `exacto`.

`porque` da la razón en una o dos frases. `partes` es `[["parte","tipo","razón"]]` si mezcla tipos, o `[]`. Sumar o promediar no lo vuelve estimado: vale lo que su parte menos firme.

## No repetir

Ya existen, en «Servicios básicos»: `precio-alimentos-anual`, `precio-alimentos-mes`, `mercado-total`, `mercado-total-cambio`, `mercado-papa`, `precio-papa`, `precio-cebolla`, `precio-limon`, `precio-tomate`, `precio-zanahoria`, `precio-pollo`. Si una corrección toca alguna, decirlo aparte.
