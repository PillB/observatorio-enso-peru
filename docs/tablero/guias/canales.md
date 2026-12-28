# Canales: ¿abrieron las agencias?

**Cuándo:** Cada mañana, y cada vez que una agencia cierra o vuelve a abrir. Cada dato vale 12 horas.

![La consola con datos inventados](img/canales.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. Elija la pestaña **Agencias: ¿abrieron?** y toque **Llenar las N que faltan**.
2. En la lista de arriba, quite la marca de las agencias que **no** están como las demás.
3. Elija **Abierta** y toque **Guardar**. Quedan guardadas todas las marcadas.
4. Con cada agencia distinta: **Llenar**, su estado, por qué no atiende y, si lo sabe, cuántos clientes se quedaron sin atención.

## Para no equivocarse

* **Clientes sin atender** vacío quiere decir «no se sabe». Escriba 0 solo si nadie se quedó sin atención.
* Una agencia puede estar bien por dentro y no poder abrir porque no se llega: eso va en la pestaña **Entorno de la sede**, que vale 6 horas.
* **Llenar las N que faltan** sale solo con agencias que nunca reportaron. Desde el segundo día use **Sin cambios desde la última carga**: lea cada valor, quite la marca de las que cambiaron y confirme. Esas se corrigen con **Editar**.
* A la cuarta vez seguida sin cambios, abra la agencia con **Editar** y revise cada campo.
* La hora del dato es cuándo se supo, no cuándo se escribe. Si no la toca, es la de ahora.
* No escriba nombres, documentos ni teléfonos de nadie.

## Si algo sale mal

| Qué ve | Qué hacer |
|---|---|
| «Otra persona guardó este dato mientras usted escribía» | Compare las dos versiones y elija. Lo suyo no se perdió |
| «Sin conexión» | No cierre la página. Cuando vuelva la red, toque **Guardar** otra vez |
| «La sesión venció» | Entre con la misma cuenta: lo que escribió sigue ahí |
| Se equivocó y ya guardó | **Editar** y guardar de nuevo. **Historial** muestra lo anterior |
| «Modo demostración» | Solo datos inventados: todavía no escriba nada real |

Permisos de esta cuenta: `continuidad` y `entorno`. La referencia técnica está en [interno.md](../interno.md).
