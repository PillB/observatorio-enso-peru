# Personas: salud del personal

**Cuándo:** Una vez al día, por departamento. Cada dato vale 24 horas.

![La consola con datos inventados](img/personas.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. En **Salud del personal**, toque **Agregar** la primera vez, o **Editar** en el departamento.
2. Escriba la dotación y los totales de hoy: enfermos, internados, en estado crítico, ausentes y con la
   vivienda afectada (cuántas personas, no cuántas casas).
3. Toque **Guardar**.

## Para no equivocarse

* **Solo totales, nunca nombres.** Si escribe de 1 a 4, el campo cambia a «menos de 5» y el número no sale de su equipo.
* Vacío quiere decir «no se sabe». 0 quiere decir que alguien lo confirmó.
* Si el total abarca a casi todo el departamento, el tablero no lo acepta porque señalaría a cada persona. Déjelo vacío y cuente a quienes faltan en **Ausentes**.
* Con 1 a 4 personas en el departamento, llene solo la dotación.
* La hora del dato es cuándo se supo, no cuándo se escribe. Si no la toca, es la de ahora. En el Tablero se ve el dato más nuevo por esa hora: uno de antes queda solo en el historial.
* No escriba nombres, documentos ni teléfonos de nadie.

## Si algo sale mal

| Qué ve | Qué hacer |
|---|---|
| «Otra persona guardó este dato mientras usted escribía» | Compare las dos versiones y elija. Lo suyo no se perdió |
| «Piura ya tiene un registro de hoy» | Toque **Abrir el guardado** y edite ese: cada departamento lleva uno solo |
| «Sin conexión» | No cierre la página. Cuando vuelva la red, toque **Guardar** otra vez |
| «Tiene cambios sin guardar. ¿Salir igual?» | **Seguir aquí** los deja como estaban. **Salir sin guardar** los borra |
| «La sesión venció» | Entre con la misma cuenta: lo que escribió sigue ahí |
| Se equivocó y ya guardó | **Editar** y guardar de nuevo. **Historial** muestra lo anterior |
| «Modo demostración» | Solo datos inventados: todavía no escriba nada real |

Permisos de esta cuenta: `salud_personal`. La referencia técnica está en [interno.md](../interno.md).
