# Seguimiento: medidas y hechos externos

**Cuándo:** Cuando se aprueba o cambia una medida, o cuando una fuente que el tablero no lee solo publica algo importante.

![La consola con datos inventados](img/seguimiento.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. En **Medidas**, toque **Agregar una medida**, escriba qué se hará, el plazo, el área y el estado.
2. Cuando avance, toque **Editar** y cambie el estado.
3. En **Hechos externos a mano**, copie lo que dijo la institución, su enlace y hasta cuándo vale.

## Para no equivocarse

* En un hecho externo, **Nivel que dio la fuente** es el de la institución, no el suyo. Si no dio nivel, déjelo vacío.
* Un hecho vencido se sigue viendo dos días, marcado como vencido.
* Quien tiene el rol `admin` ve **Configuración**: cuánto vale cada dato y el orden de los peligros. Marque **Este orden salió de la votación** solo cuando sea cierto.
* La hora del dato es cuándo se supo, no cuándo se escribe. Si no la toca, es la de ahora.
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

Permisos de esta cuenta: `medida` y `registro_externo`; con el rol `admin`, también la configuración. La referencia técnica está en [interno.md](../interno.md).
