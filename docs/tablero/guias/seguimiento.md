# Seguimiento: medidas y hechos externos

**Cuándo:** Cuando se aprueba o cambia una medida, o cuando una fuente que el tablero no lee solo publica algo importante.

![La consola con datos inventados](img/seguimiento.png)

## Paso a paso

Entre a `/admin/tablero.html` con la cuenta de su área. Funciona en el teléfono y en la computadora.

1. En **Medidas**, toque **Agregar una medida**, escriba qué se hará, el plazo, el área y el estado.
2. Cuando avance, toque **Editar** y cambie el estado.
3. En **Hechos externos a mano**, toque **Agregar un hecho**. Elija el tema, busque el lugar por su nombre y escriba qué pasó en una frase.
4. Complete lo que la fuente dé: detalle, cuándo empezó, una cifra con su unidad, los daños. Lo que no diga, déjelo vacío.
5. Escriba la fuente, su enlace, si está confirmado y hasta cuándo vale, y toque **Guardar**.
6. Si aparece «Quizá ya está en lo oficial» y es el mismo, toque **Es este**: el hecho queda enlazado a ese dato. Si es otro, guarde igual.

## Para no equivocarse

* Cada hecho se ve en el tablero, en el detalle de su tema, como «Anotado por el equipo». Su cifra no se suma a las oficiales.
* **Detalle** lo lee todo el que entra al tablero. **Nota** queda solo en la consola.
* **Confirmado** es que lo dijo la institución a cargo, o dos fuentes que no se copian. Lo que está por confirmar se ve, sin color.
* **Lo vio el equipo** aparece cuando el tablero trabaja con datos reales. Solo se muestra a quien tiene acceso a lo interno, y no lleva daños.
* No nombre una agencia por su código: el hecho lo lee gente de afuera.
* Un hecho antiguo con cifra y sin unidad pide la unidad al volver a guardarlo.
* En los daños, vacío es «no se sabe» y 0 es que no hubo.
* Si cambió, edite el mismo hecho; no agregue otro. Cuando acabe, ponga **Ya terminó**. Si era falso, **Era falso o se anotó por error**, y diga por qué en la nota.
* En un hecho externo, **Nivel que dio la fuente** es el de la institución, no el suyo. Si no dio nivel, déjelo vacío.
* Un hecho vencido se sigue viendo dos días, marcado como vencido.
* Quien tiene el rol `admin` ve **Configuración**: cuánto vale cada dato y el orden de los peligros. Marque **Este orden salió de la votación** solo cuando sea cierto.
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
| «Ya hay uno parecido» | Alguien pudo anotarlo antes. Si es el mismo, vuelva sin guardar y edite ese |
| «No se pudo comparar con lo oficial» | Mire en el tablero si ya está. Puede guardar igual |
| La franja de arriba pide datos inventados | Todavía no escriba nada real en esa pestaña |

Permisos de esta cuenta: `medida` y `registro_externo`; con el rol `admin`, también la configuración. La referencia técnica está en [interno.md](../interno.md).
