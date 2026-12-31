# Seguridad: equipo y entorno

**Cuándo:** En cada cambio de turno. El equipo vale 12 horas y el entorno, 6.

![La consola con datos inventados](img/seguridad.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. En **Equipo de seguridad**, toque **Agregar** y elija departamento, función y turno.
2. Escriba cuántos hacen falta, cuántos están, cuántos no pueden venir y cuántos están en reserva.
3. Marque los sistemas caídos y toque **Guardar**.
4. En **Entorno de la sede**, diga si se llega a cada agencia y quién lo vio.

## Para no equivocarse

* La próxima vez no hace falta agregar: toque **Editar** en la misma fila.
* Si nadie lo verificó, elija **No se sabe**. Es mejor que suponer que se llega.
* La hora del dato es cuándo se supo, no cuándo se escribe. Si no la toca, es la de ahora. En el Tablero se ve el dato más nuevo por esa hora: uno de antes queda solo en el historial.
* No escriba nombres, documentos ni teléfonos de nadie.

## Si algo sale mal

| Qué ve | Qué hacer |
|---|---|
| «Otra persona guardó este dato mientras usted escribía» | Compare las dos versiones y elija. Lo suyo no se perdió |
| «Sin conexión» | No cierre la página. Cuando vuelva la red, toque **Guardar** otra vez |
| «Tiene cambios sin guardar. ¿Salir igual?» | **Seguir aquí** los deja como estaban. **Salir sin guardar** los borra |
| «La sesión venció» | Entre con la misma cuenta: lo que escribió sigue ahí |
| Se equivocó y ya guardó | **Editar** y guardar de nuevo. **Historial** muestra lo anterior |
| «Modo demostración» | Solo datos inventados: todavía no escriba nada real |

Permisos de esta cuenta: `equipo_seguridad` y `entorno`. La referencia técnica está en [interno.md](../interno.md).
