# Gestión del riesgo: catálogo de sedes e inspecciones

**Cuándo:** El catálogo, una vez y cuando cambie una sede. Las inspecciones, después de cada visita.

![La consola con datos inventados](img/gestion-riesgo.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. En Excel, seleccione la tabla de sedes **con su fila de títulos** y cópiela.
2. En **Catálogo de sedes**, toque **Pegar desde Excel** y pegue.
3. Lea la vista previa: qué es nuevo, qué cambia y qué hay que corregir. Se ven veinte filas, con las fallas primero; **Ver todas** abre el resto.
4. Corrija ahí mismo o en Excel hasta que no quede nada por corregir, y toque **Guardar**.

## Para no equivocarse

* Las columnas se reconocen por su título, en cualquier orden. Las mínimas son Sede, Nombre, Clase, UBIGEO, Latitud y Longitud. Las que no se reconocen no se envían.
* Una columna que no viene deja el dato como estaba. Una celda vacía lo borra, menos en «Activa», que queda igual.
* «El punto cae fuera del distrito» es un aviso: revise las coordenadas o el UBIGEO. Se puede guardar igual.
* Un número como «3,800» se puede leer de dos maneras: escríbalo sin separar los miles.
* Un umbral de río sin **Confirmado por** es solo una referencia y no enciende ninguna alerta.
* La hora del dato es cuándo se supo, no cuándo se escribe. Si no la toca, es la de ahora. En el Tablero se ve el dato más nuevo por esa hora: uno de antes queda solo en el historial.
* No escriba nombres, documentos ni teléfonos de nadie.

## Si algo sale mal

| Qué ve | Qué hacer |
|---|---|
| «Otra persona guardó este dato mientras usted escribía» | Compare las dos versiones y elija. Lo suyo no se perdió |
| «Ese código ya existe» | Cámbielo, o toque **Abrir el guardado** para editar esa sede |
| «Sin conexión» | No cierre la página. Cuando vuelva la red, toque **Guardar** otra vez |
| «Tiene cambios sin guardar. ¿Salir igual?» | **Seguir aquí** los deja como estaban. **Salir sin guardar** los borra |
| «La sesión venció» | Entre con la misma cuenta: lo que escribió sigue ahí |
| Se equivocó y ya guardó | **Editar** y guardar de nuevo. **Historial** muestra lo anterior |
| «Modo demostración» | Solo datos inventados: todavía no escriba nada real |

Permisos de esta cuenta: `sede`, `continuidad`, `entorno`, `inspeccion` y `registro_externo`. La referencia técnica está en [interno.md](../interno.md).
