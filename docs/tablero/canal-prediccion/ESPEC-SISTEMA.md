# Especificación del sistema

Cómo se une todo. El detalle de operación está en [operacion.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/operacion.md), y el del documento, en [contrato.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/contrato.md). Si no coinciden, mandan ellos y el código.

## De punta a punta

```
16 fuentes oficiales
   │  cada 3 horas: .github/workflows/cadenas-datos.yml → python -m tools.cadenas_refresca
   ▼
lectores (datos_*.py, cultivos_*.py)     se detienen y dicen por qué; nunca entregan a medias
   ▼
historia en la rama data-cadenas         refresco.py junta y anota lo que la fuente corrigió (revisiones.csv)
   ▼
lunes, desde las 04:00 de Lima           firma_viva.py: ¿cada modelo sigue mereciendo su firma?
                                         pronostico_sello.py y pronostico_canasta_sello.py: sellan, y no se reescribe
   ▼
documento.py arma cadenas.json           esquema tablero-cadenas/1
   ▼
documento.js y reglas-*.js (K1 a K29)    lo que afirma de más no se dibuja, y dice qué regla rompió
   ▼
rama data-cadenas → functions/_lib/cadenas-datos.js → página (datos.js)
                                         si lo del robot no pasa la revisión, va la copia del sitio
```

## Las reglas que no se rompen

1. **Dos preguntas, dos listas.** Lo que se pronostica (ŷ) y lo que un vínculo mueve (β) no se mezclan. La importancia de una señal en un modelo nunca se muestra como efecto.
2. **Solo lo que se sabía.** Cada cifra lleva `publicado`, el primer día en que se pudo conocer. Un modelo no usa nada posterior a la fecha de su pronóstico.
3. **Nadie firma lo suyo.** Quien mide no firma; quien firma repite la cuenta por su lado.
4. **Una parte mala no tumba a las demás.** Cada parte entra o sale sola.
5. **Callar es una respuesta.** Después de un salto de precio, o donde el precio oficial se repite, no hay pronóstico.
6. **Regla, parte firmada y documento viajan juntos.** Una regla nueva con un documento viejo lo rechaza; la página cae a la copia del sitio.
7. **Nada depende de una sesión abierta.** Hay una excepción, el diésel (`data-combustibles`), y el sistema aguanta que falte.

## Cómo se unirán los modelos (en prueba hasta el miércoles 6)

Hoy cada caja vive sola. La forma que se está probando:

* Cada modelo sigue aparte y entrega **caminos enteros** (100 o más) y no un solo valor.
* **Una sola capa** encima los lee: los ordena como en semanas pasadas, sin tocar el rango de ninguno.
* Esa capa solo lee salidas selladas. Nunca corrige hacia atrás a un modelo.
* El mapa de causas se dibuja a mano. No sale de un programa.
* No se multiplican eslabones para dar un efecto total, salvo que dé lo mismo que medirlo directo.

Las catorce pruebas, sus dueños y lo que ha salido: [PRUEBAS.md](PRUEBAS.md).

## Qué pasa cuando algo falla

| Falla | Qué ve quien mira | Qué hace el equipo |
|---|---|---|
| Una fuente no responde | Lo último bueno, con su fecha | Nada: se pregunta otra vez en tres horas |
| Una fuente cambió de forma | Lo mismo | `estado.json` dice qué campo; se corrige el lector ([el plan para fuentes que cambian](../../../AGENT.md)) |
| Un pronóstico pierde su firma | «Sin pronóstico» en ese alimento | Modelos y Validación lo miran |
| El robot se detiene un día | La fecha del dato | `watchdog.yml` avisa |

## Lo que el sistema no tiene todavía

* El trabajo de cada tres horas no ha corrido en GitHub: corre cuando el PR 593 entre a `main`.
* Una alarma para entradas que llegan bien formadas y equivocadas (prueba S8).
* Un candidato que se selle solo cada lunes al lado de los que publican (entrega del domingo 3).
