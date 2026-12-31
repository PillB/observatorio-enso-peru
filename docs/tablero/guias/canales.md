# Canales: ¿abrieron las agencias?

**Cuándo:** Cada mañana, y cada vez que una agencia cierra o vuelve a abrir. Cada dato vale 12 horas.

![La consola con datos inventados](img/canales.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

**Una mañana normal**, con lo de ayer ya cargado:

1. Elija la pestaña **Agencias: ¿abrieron?** y toque **Sin cambios desde la última carga**.
2. Lea cada fila. Quite la marca de las que cambiaron y toque **Siguen igual: confirmar**.
3. Con cada una que cambió: **Editar**, su estado de hoy y **Guardar**.
4. Las que se confirmaron tres veces seguidas salen aparte, con todos sus campos. Léalos y marque **Revisé cada campo y siguen igual**.

**La primera vez, o si casi todas cambiaron:**

1. Toque **Llenar las N que faltan** o **Llenar las N que vencieron**.
2. Deje marcadas solo las que están como la mayoría. Las que ayer estaban distinto empiezan sin marcar.
3. Elija **Abierta** y toque **Guardar**. Quedan guardadas todas las marcadas.
4. Con cada agencia distinta: **Llenar** o **Editar**, su estado, por qué no atiende y, si lo sabe, cuántos clientes se quedaron sin atención.

## Para no equivocarse

* **Clientes sin atender** vacío quiere decir «no se sabe». Escriba 0 solo si nadie se quedó sin atención.
* Una agencia puede estar bien por dentro y no poder abrir porque no se llega: eso va en la pestaña **Entorno de la sede**, que vale 6 horas.
* **Mire esto antes de guardar** señala un valor raro, como una fecha que ya pasó. Corríjalo o toque **Está bien: guardar así**.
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

Permisos de esta cuenta: `continuidad` y `entorno`. La referencia técnica está en [interno.md](../interno.md).
