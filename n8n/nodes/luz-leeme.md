# Cortes de luz de Osinergmin

Rama solo de datos. La escribe el flujo de n8n `n8n/cortes-luz/`, en un solo commit por corrida. No editar a mano.

Fuente: [Monitoreo de Interrupciones de Osinergmin](https://gisem.osinergmin.gob.pe/InterrupcionesxSE/), que muestra los últimos 30 días.

- `cortes_luz.csv`: una fila por corte. Horas de Lima.
- `estado.json`: cómo terminó la última corrida y el resumen de las últimas 24 horas.

| Columna | Qué es |
|---|---|
| `registro` | Código del corte en Osinergmin |
| `inicio`, `fin`, `horas` | Cuándo empezó y terminó, y cuánto duró. `fin` vacío es «sin hora de fin»: no prueba que siga cortado |
| `departamentos`, `provincias`, `lugares`, `ubigeos` | Zonas afectadas, separadas por «; ». Un ubigeo terminado en 0000 solo dice el departamento |
| `empresa`, `motivo`, `causa`, `detalle`, `origen` | Lo que informó la empresa. Al detalle se le quitan correos, celulares y DNI |
| `usuarios` | Usuarios afectados por el corte entero, no por cada lugar |
| `registrado` | Cuándo lo registró la empresa, a veces más de un día después |
| `repetido_de` | Otro registro con la misma empresa, inicio, usuarios y lugares. No contarlo dos veces. Se cuenta el que trae la hora de fin |
| `retirado` | `si`: la fuente dejó de mostrarlo antes de cumplir 30 días |
