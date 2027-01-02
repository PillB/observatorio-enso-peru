# Lo que no está en el repositorio

El equipo de ahora comparte una carpeta que pillb1 no ve. Aquí está qué hay en ella, qué se puede volver a hacer y qué no. Cada agente detalla lo suyo en su archivo, en «Lo que solo existe fuera del repositorio».

| Qué | Cuánto pesa | ¿Se puede volver a hacer? | Cómo, o qué hacer sin eso |
|---|---|---|---|
| Historia de precios, toneladas y orígenes del MIDAGRI desde 2019 | 45 MB | Sí | La deja `cadenas-datos.yml` en la rama `data-cadenas` en su primera corrida. En una carpeta vacía: `python -m tools.cadenas_refresca --rama /tmp/rama`, 7 minutos |
| Clima por provincia desde 1981 | 40 MB | Sí | `cultivos_nasa.py` y `cultivos_piscot.py`; lo de cada día, la misma ronda |
| Daños, vías, precios en chacra, siembras, agua, insumos | 12 MB | Casi todo | `python -m tools.cadenas_datos`, `cadenas_chacra`, `cadenas_agua`, `cadenas_emergencias`, `cadenas_emmsa` |
| Emergencias viales de Provías desde 2018 | 1 MB | **Solo desde el Perú** | Su servidor no responde a programas de fuera. Se copia aquí cuando Datos confirme que se puede |
| Cierres por protesta con fecha, 2019 a agosto de 2026 | 0,2 MB | A mano | Salen de los reportes mensuales de la Defensoría. Se copia aquí cuando Datos confirme |
| Registro de todos los modelos probados (`intentos.csv`) | 0,2 MB | No | Se copia aquí, sin lo que siga sellado |
| Pesos de Chronos-2-Synth | 454 MB | Sí | Se bajan de su página; la huella y la licencia van con la entrega del domingo 3 |
| Pronósticos guardados de cada lunes de 2019 a 2023 | 39 MB | Sí, con horas de máquina | `pronostico_banco.py` |
| Capturas, película y material de los lectores | 110 MB | Sí | Con las pruebas de navegador |
| Informes de la investigación para unir modelos | 0,1 MB | No | Su resumen está en [PRUEBAS.md](PRUEBAS.md); se copian aquí revisados |

**No se comparte y no hace falta para seguir:** los renglones de la encuesta de hogares del INEI (cada equipo los baja del INEI y aquí van solo totales), lo que sigue sellado y el material privado de la persona a cargo. Lo que pide la pantalla está completo en [ESPEC-USUARIO.md](ESPEC-USUARIO.md).

**Permisos que pillb1 necesita y que solo da la persona a cargo:** escribir en este repositorio y, si va a mirar la versión con cuenta, una cuenta del sitio. Nada de lo demás pide una llave.
