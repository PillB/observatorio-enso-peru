"""El nombre con que este proyecto se presenta ante las fuentes. Está aquí y en ninguna otra parte.

Dice qué es (un programa automático de un proyecto de datos abiertos) y no de quién: sin personas, cuentas, correos, teléfonos ni
la dirección del repositorio o del sitio. Es uno solo y siempre el mismo: no se cambia para pasar un rechazo ni se copia el de un
navegador o el de otra institución (AGENT.md, sección 5). ``n8n/nombre.mjs`` lo repite y ``tests/test_nombre_generico.py`` comprueba
que son iguales. Solo ASCII y sin dependencias: lo usan también los programas que corren sueltos en una computadora."""

AGENTE = "proyecto-datos-abiertos"
UA = f"{AGENTE}/1.0 (programa automatico)"
#: Los nombres por los que un robots.txt puede hablarnos: el de hoy y el que se usó hasta diciembre de 2026.
AGENTES_ROBOTS = (AGENTE, "observatorio-enso-peru")
