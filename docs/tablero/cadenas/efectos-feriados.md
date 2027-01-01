# E11 · Cuánto menos llega a Lima en la semana de un feriado

**Escrito el 1 de enero de 2027, antes de cruzar un solo feriado con lo que llegó.** La pregunta es de [Métodos](metodos.md); la cuenta, de Efectos. No se abre hasta que Validación la apruebe.

**Para qué sirve.** La Panamericana Sur se cortó en la semana de Navidad. Sin esta cifra no se puede decir cuánto de lo que faltó es por la vía y cuánto por el feriado, y cada fin de año parecerá una emergencia.

## La pregunta

**Una principal:** cuánto cambia lo que llega de papa, cebolla, limón, tomate y zanahoria **la semana de un feriado** que cae de lunes a sábado, en % de lo normal de ese mes. Los cinco pesan lo mismo. Se espera que baje.

**Al lado, sin palabra propia:** la semana anterior, la siguiente, y las tres juntas. Si las tres juntas dan cerca de cero, el feriado mueve la fecha y no la cantidad.

## La cuenta

* **Feriados:** los 16 nacionales, cada uno desde su ley. Jueves y Viernes Santo por el calendario. Sin los «días no laborables», que son solo para el Estado. De enero de 2019 a diciembre de 2025: 69 semanas con feriado, en 34
  episodios separados por 4 semanas. Para comparar hay 12 semanas en que la fecha todavía no era feriado, y 12 en que cayó en domingo.
* **Lo normal** de un mes sale de sus semanas **sin** feriado, en los otros años. Si llevara las de feriado, el efecto se taparía en parte a sí mismo.
* **Las cinco semanas a la vez** (dos antes, la del feriado, dos después). En diciembre hay tres feriados seguidos: mirando uno solo, se compararía contra semanas infladas o vacías por los otros.
* **No hay con quién comparar en la misma semana:** un feriado es para todos. Se compara con otras semanas de ese mes y de esa campaña, y el error cuenta semanas, no alimentos: cinco alimentos que caen juntos son un solo caso.
* **La prueba de azar no usa el calendario de otra campaña,** que cae casi en las mismas fechas. Corre el de cada campaña un número distinto de semanas, mil veces.

## Las pruebas

| | Qué se pide |
|---|---|
| E1 | 8 episodios o más, separados por 4 semanas sin feriado |
| E2 | Dos semanas antes no pasa nada. La semana anterior no cuenta: comprar antes del feriado es parte del efecto |
| E3 | **Las mismas fechas cuando todavía no eran feriado** (9 de diciembre y 6 de agosto hasta 2021, 23 de julio hasta 2022, 7 de junio hasta 2023) no mueven nada. Los feriados que caen en domingo, tampoco |
| E4 | Con el calendario corrido, menos de 5 de cada 100 veces sale algo así |
| E5 | No depende de un solo feriado ni de un solo año |
| E6 | Igual sin la cuarentena de 2020, con doce alimentos frescos y sin descontar la campaña |
| E8 | 2026, cerrado: lo abre Validación una sola vez |
| E9 | Corregido por **nueve** hipótesis: las ocho de antes y esta |

## Lo que no alcanza a separar

* **Algo que pase todos los años en esa semana y no sea el feriado.** La última semana de diciembre siempre es la última de diciembre. Lo ayudan a separar Semana Santa, que va del 28 de marzo al 18 de abril, los feriados nuevos y los que caen en domingo.
* **Cuánto pasa un feriado a los precios.** No se pregunta aquí.
* En esos días el mercado **sí informa**: de 59 feriados con fecha fija entre lunes y sábado no falta ninguno. Una caída no sale de un día sin informar. Esto se miró contando qué días traen dato, sin ver cuánto llegó, salvo cuántos dicen cero (de 0 a 7 de 59, según el alimento).
* La cifra se lee sobre un mes que incluye las semanas de al lado. Si en ellas entra de más, la caída sale algo más chica: en un mercado inventado con −17, da −16,3.

## Lo que se entrega

1. El vínculo, con la misma forma que los demás.
2. Para la pantalla: **qué trae una Navidad normal**, la semana del 25 de diciembre contra las semanas sin feriado a 4 o menos de distancia, el total y cada alimento, de 2019 a 2025: la del medio, la menor y la mayor. Es una descripción, no un efecto.

El código y sus pruebas ya están: `python/enso/cadenas/efectos_feriados.py`. Solo se probó con mercados inventados.
