# Tareas

Actualizado: 2 de enero de 2027, 01:15 de Lima. Las de cada agente, con sus subtareas, están en `agentes/<rol>.md`. Aquí van las de la dirección y lo que cruza roles. `libre` es lo único que se toma sin preguntar; cómo, en [RELEVO.md](RELEVO.md).

| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde |
|---|---|---|---|---|---|
| DIR-01 | Publicar «Ruta de los alimentos», versión corregida | Unir Cultivos · volver a hacer el documento · todas las pruebas · una corrida de GitHub · unir a `main` | en curso, dirección | Está en `/publico/cadenas` y se vio en computadora y teléfono | [PR 593](https://github.com/PillB/observatorio-enso-peru/pull/593), rama `claude/project-thread-mu53k5` |
| DIR-02 | Primera corrida sola en GitHub | Lanzarla · ver `data-cadenas` · ver que la página la toma | espera a DIR-01 | `estado.json` sin fallas nuevas, y la página dice la fecha de esa corrida | `cadenas-datos.yml` |
| DIR-03 | Primer sello, lunes 4 a las 04:20 | Mirar el sello · qué alimentos callan y por qué · avisar | espera a DIR-02 | Hay sello del 4 de enero, hecho antes de un precio de esa semana | rama `data-cadenas` |
| DIR-04 | Entrega chica del domingo 3, 10:00 | Sello al lado para las toneladas · red propia con entrenamiento según el dato · rango que se ensancha tras un salto (firmado) · qué alimentos subieron lo básico (firmado) · «7 de cada 10» en el puesto cuando el alimento viene subiendo | en curso | Firmada por Validación, leída por otro equipo, en verde | ramas `4cjc58`, `i9hccv`, `qe5pec` |
| DIR-05 | Unir los modelos en un sistema | S1 a S14 | en curso | La tabla de [PRUEBAS.md](PRUEBAS.md), completa | PR 647 |
| DIR-06 | Cada cifra leída por una herramienta, vista en su original | Solo las que vayan a una pantalla o al informe | libre | Enlace, página y frase del original | – |
| DIR-07 | Una persona real lee las seis vistas | Tres personas, sin ayuda, 30 segundos cada una | libre (la pide la persona a cargo) | Qué entendió cada una, escrito | – |
| DIR-08 | Abrirla en un iPhone, en Safari y con un lector de pantalla de verdad | – | libre | Capturas y lo que falló | – |
| DIR-09 | Alarma para entradas que llegan bien formadas y equivocadas | Lo que salga de S8 | espera a S8 | Diez fallas de diez detienen lo que depende de ellas | `datos_*.py`, `ronda.py` |
| DIR-10 | Crédito del campo en años de El Niño | Buscar la serie por departamento · mirar 2017 y 2023 | libre | Una frase con su fuente, o por qué no se puede | Datos |
| DIR-11 | Informe de cierre, jueves 7 | Juntar libros de los agentes · lo que sirvió, lo que no, lo que se paga · qué sigue | espera a DIR-05 | La persona a cargo lo recibió | – |
| DIR-12 | Mantener este relevo al día | Subir los archivos de los agentes en cada vuelta | en curso | Ninguno tiene más de un día de atraso con su estado | esta rama |
| DIR-13 | Que nadie deje un modelo que no alcanzó | Lista de cada rol · Validación fija la prueba nueva de cada uno | en curso | Cada rol con modelos tiene su lista en `agentes/`, con su prueba fijada por Validación | [ESPEC-MODELOS.md](ESPEC-MODELOS.md) |
| DIR-14 | Todos los alimentos y la canasta básica | Orden por lo que pesan en lo que se come · regla simple y rango de cada uno · firma · cómo se ven 60 en una pantalla de 30 segundos | en curso, Modelos y Diseño | Cada alimento del mayorista sale con su pronóstico o dice por qué calla | Modelos |
