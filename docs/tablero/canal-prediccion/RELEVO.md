# Relevo: cómo pillb1 toma este proyecto

Para cuando pillb1 vuelva (su regreso está previsto para el lunes 4 de enero). Está pensado para empezar sin preguntarle nada a nadie. **GitHub manda sobre esta página:** antes de actuar, mire el estado de hoy.

## Los primeros 30 minutos

1. Lea [`AGENT.md`](../../../AGENT.md) y [docs/process/RELEVO.md](../../process/RELEVO.md), que dicen cómo se trabaja en todo el repositorio.
2. Lea aquí, en orden: [lo que quiere la persona a cargo](ESPEC-USUARIO.md), [el sistema](ESPEC-SISTEMA.md), [los programas](ESPEC-PROGRAMAS.md), [cómo se investiga](ESPEC-INVESTIGACION.md), [los modelos](ESPEC-MODELOS.md), [las pruebas en curso](PRUEBAS.md) y [las tareas](TAREAS.md).
3. Lea los comentarios de este PR: son lo que cada agente hace **ahora**.
4. Mire [lo que no está en el repositorio](FALTA.md) antes de prometer algo.
5. Corra las pruebas de [ESPEC-PROGRAMAS.md](ESPEC-PROGRAMAS.md). Si algo falla en `main`, eso va primero.
6. Escriba aquí su primer comentario: `### pillb1 · hh:mm de Lima`.

## Cómo se toma una tarea sin que dos equipos la hagan

La misma regla de la [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234), pero **en este PR**. La primera línea de un comentario nuevo:

```
TOMO MOD-07 · pillb1 · hasta 04/01 18:00 · qué voy a hacer
SIGO MOD-07 · pillb1 · hasta 04/01 22:00 · qué falta
LIBERO MOD-07 · pillb1 · rama y commit · qué quedó hecho y qué falta
HECHO MOD-07 · pillb1 · rama y commit · cómo se comprobó
```

1. **Solo se toma lo que en [TAREAS.md](TAREAS.md) o en el archivo del agente dice `libre`.** Lo que dice `en curso` tiene dueño: se le pide en su comentario.
2. **Gana el `TOMO` más antiguo.** Publique, espere un minuto y vuelva a leer. Si otro llegó antes, `LIBERO`.
3. **Como máximo seis horas adelante.** Al vencer sin `SIGO`, queda libre.
4. Suba lo hecho a su rama antes de liberar o de que venza.
5. **No se escribe en la rama de otro.** Si hay que seguirla, se parte de ella en una rama propia.
6. Dos pruebas no se corren sobre las mismas semanas del examen. Validación es la única que lo abre, sea de qué equipo sea.

**Si el equipo de ahora se detiene** (ningún comentario de este PR cambia en tres horas), pillb1 puede tomar también lo que dice `en curso`, con `TOMO` y partiendo del último commit de esa rama. La dirección pasa igual: `TOMO DIR`.

## Cómo se arma el mismo equipo

Trece roles, un hilo cada uno. Qué hace cada uno y el texto para arrancarlo: [EQUIPO.md](EQUIPO.md) y `agentes/<rol>.md`. Con menos cupo, en este orden: dirección, modelos, validación, datos, diseño; después, métodos, efectos, cultivos; y al final los demás. **Validación nunca es la misma sesión que hizo lo que firma.**

## Lo que solo decide la persona a cargo

Publicar algo nuevo, unir a `main` sin su sí, cambiar secretos o cuentas, gastar en una máquina, y todo lo que no se pueda deshacer. Su sí por el PR 593 corregido ya está: se une cuando la corrida completa sale en verde.

## Fechas que no esperan

| Cuándo (Lima) | Qué | Qué se mira |
|---|---|---|
| Domingo 3, 10:00 | Se cierra la entrega chica | Lo que no esté firmado y subido espera |
| Lunes 4, 04:20 | Primer sello | En `data-cadenas`, `estado.json` y el sello de la semana. Si la ronda falla, lo intentan las de las 07:20 y 10:20 |
| Miércoles 6, mediodía | Resultados de S1 a S14 | [PRUEBAS.md](PRUEBAS.md) |
| 6, 13 y 27 de enero | El limón después de la lluvia | Lo que se escribió antes contra lo que pasó |
| Jueves 7 | Informe de cierre | Lo que sirvió, lo que no y lo que se paga |
| 15 de enero | Informe nuevo del ENFEN | La duración de El Niño se pone al día sola; comprobarlo |
| 25 de enero | Vencen dos firmas: puesto y lo básico | Se renuevan solas si siguen mereciéndolo; comprobarlo |
