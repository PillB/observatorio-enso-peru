# Cortes de luz de Osinergmin (propuesta, en revisión)

Flujo de n8n que lee el [Monitoreo de Interrupciones de Osinergmin](https://gisem.osinergmin.gob.pe/InterrupcionesxSE/) y publica un CSV con cada corte: zona, inicio, fin, causa, empresa y usuarios. La propuesta es pasarlo al n8n del proyecto: en un equipo local solo corre si está encendido.

`enso-n8n-cortes-luz.json` es la versión para el n8n del proyecto. Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)`. No trae claves y no usa ningún modelo de IA. No se edita a mano: sale de `n8n/cortes-luz.mjs`, `n8n/lib/luz*` y `n8n/nodes/luz-*` con `node n8n/build.mjs`.

## Estructura

```mermaid
flowchart TD
  T["Seis veces al día · Ejecutar a mano"] --> C["Configuración"]
  C --> G["Leer rama y Leer CSV publicado<br/>en el mismo commit"]
  G --> O["Pedir cortes a Osinergmin<br/>un pedido: los últimos 30 días"]
  O --> A["Armar tabla<br/>comprobar, una fila por corte, unir con lo publicado"]
  A --> W["Crear árbol y Crear commit<br/>el CSV, si cambió, y estado.json"] --> P["Publicar<br/>sin forzar; crea la rama si falta"] --> R["Resumen"]
```

| Tramo | Qué hace | Si falla |
|---|---|---|
| Pedido | Un solo pedido por corrida, a `ConsultaAlerta`, el servicio que usa la propia página. Unos 900 KB | Tres intentos; luego termina en error sin publicar |
| Comprobación | Exige las columnas, las fechas y los ubigeos conocidos | Termina en error si la respuesta viene vacía, con otro formato, sin registros nuevos en tres días o sin más de uno de cada cinco cortes ya conocidos de esos 30 días |
| Tabla | Junta las filas de un mismo corte, conserva los que ya salieron de los 30 días y señala los repetidos y los retirados | No borra filas: solo las señala |
| Publicación | `cortes_luz.csv` y `estado.json` en un solo commit de la rama `data-cortes-luz`, que no se une a `main` | La rama queda como estaba. También si otra corrida publicó mientras tanto |

Corre a las 7:10, 10:10, 13:10, 16:10, 19:10 y 22:10 de Lima. Las empresas registran con retraso y completan la hora de fin después, por eso no basta una vez al día. En la lectura del 28 de diciembre, la mitad de los cortes se registró en menos de 4,6 horas y uno de cada diez tardó más de 25.

`estado.json` dice cómo terminó la última corrida (`completo` o `sin_novedades`), cuántos cortes hay, cuántos son nuevos o cambiaron y el resumen de las últimas 24 horas. Una corrida con error no lo toca: si su hora tiene más de un día, el flujo no corrió o falló.

## Resultado

**Falta la corrida real en n8n.** Al 28 de diciembre de 2026 se comprobó lo siguiente:

- Un pedido directo a Osinergmin desde un equipo en el Perú, con Node, respondió bien y trajo 1233 filas.
- `n8n/test/e2e-luz.mjs` corre este mismo archivo en n8n 2.47.7, con Osinergmin y GitHub falsos: crea la rama, repite sin novedades, recibe una hora de fin, falla en cada una de las tres escrituras, recibe una respuesta vacía y otra incompleta, y encuentra que otra corrida publicó a la vez.

La rama `data-cortes-luz` se crea con la primera corrida real.

Las columnas están explicadas en [`n8n/nodes/luz-leeme.md`](../nodes/luz-leeme.md), que es también el README de la rama de datos.

## Para que corra en la nube

1. **Probar Osinergmin desde ese n8n.** Importar el flujo y ejecutar solo hasta «Pedir cortes a Osinergmin». Respondió desde un equipo en el Perú; desde AWS no está medido. Un bloqueo no se evade: tendría que correr en el [servidor del Perú](../../docs/servidor-peru.md).
2. **Revisar la credencial.** Los cinco nodos de GitHub deben mostrar `GitHub ENSO (n8n)`.
3. **Probar sin tocar los datos.** En «Configuración», cambiar `rama` por una de prueba: el flujo la crea.
4. **Poner el «Error workflow»**, como en los otros flujos.
5. **Avisar cuando se publique**, para que no escriban dos equipos a la vez.

## Límites

- «Sin hora de fin» no prueba que el corte siga. Muchos cortes viejos nunca la reciben.
- `usuarios` es del corte entero y lo escribe la empresa. No se reparte entre lugares.
- Faltan los cortes que la empresa todavía no registró. La página no dice desde qué tamaño se reporta.
- No se publica la demanda en kW: varios valores no cuadran con los usuarios.
- `detalle` es texto libre de la empresa. Se le quitan correos, celulares y DNI; un nombre escrito allí no se detectaría. En los 662 cortes leídos el 28 de diciembre no se halló ninguno con una búsqueda por palabras.
- El sitio no lee todavía este CSV.

## Si se aprueba

Falta pasar el JSON a `n8n/dist` (de `PROPOSALS` a `WORKFLOWS` en `n8n/build.mjs`) y sumarlo a `docs/n8n.md` y al diagrama de arquitectura. Este PR, el 314 y el 315 tocan las mismas líneas de `n8n/build.mjs`, `n8n/README.md`, `.github/workflows/n8n.yml` y `docs/ROUNDS.md`: el que se una después tendrá que resolver esos choques.
