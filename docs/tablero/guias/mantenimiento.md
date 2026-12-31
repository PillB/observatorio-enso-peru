# Mantenimiento: daños y reparaciones

**Cuándo:** Cuando una brigada evalúa una agencia, y una vez al día mientras haya reparaciones. Cada dato vale 24 horas.

![La consola con datos inventados](img/mantenimiento.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

Cada día, si nada cambió, toque **Sin cambios desde la última carga**, lea cada fila y confirme. Con lo que sí cambió:

1. En **Infraestructura**, busque la agencia por código, nombre o distrito y toque **Llenar** o **Editar**.
2. Elija el daño que dio la evaluación (EDAN) y marque los sistemas afectados.
3. En **Reparación**, elija cómo va y, si hay una, la fecha de término.
4. Toque **Guardar**.

## Para no equivocarse

* Si la brigada todavía no fue, elija **Todavía no se evaluó**. «Sin daño» quiere decir que alguien lo revisó.
* Si muchas agencias están sin daño, **Llenar las N que faltan** las guarda juntas. **Llenar las N que vencieron** hace lo mismo con las de ayer.
* Lo que se confirmó tres veces seguidas sale aparte: lea todos sus campos y marque **Revisé cada campo y siguen igual**.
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

Permisos de esta cuenta: `infraestructura`. La referencia técnica está en [interno.md](../interno.md).
