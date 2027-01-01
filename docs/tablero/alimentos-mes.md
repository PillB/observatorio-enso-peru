# «Último mes» de Alimentos: cómo se renueva solo

`precios.json` es el cuadro con el que abre [Alimentos](alimentos.md). Antes era una foto preparada fuera del repositorio. Ahora lo arma el robot con las mismas filas del SIEA que
[los otros periodos](alimentos-periodos.md#cómo-se-renueva): una sola bajada, dos archivos. Bajar y calcular los dos tarda unos 11 segundos.

## Qué se compara

| Dato | Ahora | Frente a | En un año |
|---|---|---|---|
| Precio al consumidor y al por mayor | Del 1 al último día con precio en la mitad de las ciudades | El mes anterior completo | Los mismos días de hace un año |
| Lo que llega a Lima | Del 1 al último día con todos los mercados completos | Los mismos días del mes anterior | Los mismos días de hace un año |

* **Las mismas variedades** en los dos lados, como en los otros periodos. Si una papa cara deja de reportarse, el promedio no baja por eso.
* **Tres días de precio** en cada mes, como mínimo, para dar un cambio. Para nombrar un alza, cinco.
* **Un mercado que mandó una parte no es un mercado con poco.** Un día está completo si cada mercado trae al menos 9 de cada 10 de sus productos habituales y la mitad de las toneladas de un día
  suyo. El 30 de diciembre de 2026 faltaba parte de la carga, y el corte quedó en el 29. Es la falla que tuvieron huevos, leche, fideos y plátano en la foto.
* **Las carnes, la leche y el pescado** salen ahora del mismo tablero. Se comparan con noviembre entero y tienen dato de hace un año.

## Cuándo entra el mes nuevo

Cuando pasaron 10 días **y** 3 de cada 4 ciudades tienen 3 días de precio. Las ciudades reportan tres veces por semana: enero entra hacia la mitad del mes. Hasta entonces «Último mes» sigue siendo
diciembre completo frente a noviembre, y la página lo dice. «Última semana» y «Hoy» avanzan desde el primer día.

Los textos toman el nombre del mes del último precio (`delMes` en `alimentos-periodos.js`). Ningún mes está escrito a mano, y si dos fuentes del cuadro llegan a meses distintos, la página no lo dibuja.

| Alternativa | Por qué no |
|---|---|
| Cambiar de mes el día 1 | El 4 de enero compararía uno o dos días con un mes entero, y la mitad de los departamentos saldría «sin dato» |
| Quitar «Último mes» y dejar solo «cuatro semanas» | Es más ágil, pero el costo de lo básico y sus cortes (5 % y 10 %) están pensados para un mes. Se elige en «Personalizar» |

## Lo que sigue a mano

| Dato | Dónde | Cuándo cambia |
|---|---|---|
| Producción por cultivo y por departamento | `public/assets/tablero/alimentos/precios.json` del repositorio; el robot la copia | Cuando el SIEA publique otro mes. Con más de 100 días dice «Atrasado» |
| Kilos por persona y hogares que consumen cada básico | `python/enso/tablero/datos/consumo_alimentos.json` (INEI, Enaho 2025; solo totales) | Una vez al año |
| `motivo` de una variación, con su fuente | El mismo `precios.json` del repositorio | Sigue mientras la variación sea del mismo alimento y lugar |

## Qué cambió en las cifras al pasar de la foto al robot

La foto llegaba al 28 de diciembre; esta, al 30.

| Cifra | Foto | Robot | Por qué |
|---|---|---|---|
| Papa, en el mes | +29,6 % | +30,9 % | Dos días más y las mismas variedades |
| Pollo, en el mes | +6,4 % | +8,5 % | Noviembre entero, y no desde el 18 |
| Costo de lo básico más alto | Apurímac, +17,0 % | Junín, +16,6 % | Junín casi no se movió (+16,5 %); con dos días más, Apurímac queda en +16,4 % y Piura en +16,3 % |
| Departamentos críticos | 8 | 8 | Los mismos |
| Huevos, llega a Lima | +17,0 % | +17,0 % | |

**Lo que se perdió:** el aviso «en el límite» de Lambayeque y Pasco. Salía de comparar con el SISAP, que no responde desde GitHub.

## Si algo falla

Es una fuente aparte (`mes`) en `estado.json`. Si falla su cuenta, los otros periodos se renuevan igual y «Último mes» sigue con lo último bueno, su fecha y su aviso. Un cuadro más viejo, o con menos de
80 % de los alimentos, se retiene. Las causas y quién actúa: [Si algo falla](alimentos-periodos.md#si-algo-falla).

    cd python && python -m tools.alimentos_refresca --carpeta /tmp/alimentos   # deja precios.json; la copia del sitio es ese archivo
    cd python && python -m pytest tests/test_tablero_alimentos_mes.py tests/test_tablero_alimentos_refresco.py
