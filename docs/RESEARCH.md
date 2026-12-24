# Fuentes consultadas

Qué se abrió para tomar una decisión, qué dice con sus palabras y dónde contradice lo que se daba por hecho. Una entrada
por tarea, la más nueva arriba. Si una tarea ya tiene su documento con fuentes (por ejemplo
[boletin-revision](boletin-revision.md) o [complejidad](complejidad.md)), aquí no se repite.

## Roles de revisión (24 de diciembre de 2026)

Sustentan [REVIEW_ROLES.md](process/REVIEW_ROLES.md). Todas se abrieron ese día con agentes de lectura. «Resumen» quiere
decir que solo se leyó el resumen, no el texto completo.

### Dónde las fuentes corrigen el encargo

El encargo traía citas de otro proyecto. Estas no coinciden con lo que dice hoy la fuente:

| El encargo decía | La fuente dice | Qué se hizo |
|---|---|---|
| SR 11-7 de la Reserva Federal define el «effective challenge» | [SR 26-2](https://www.federalreserve.gov/supervisionreg/srletters/sr2602.htm) (17-04-2026) «supersedes and replaces SR letter 11-7». Ahora pide pericia, independencia y «organizational standing and influence». Es para bancos y deja fuera la IA generativa | Se cita SR 26-2, y solo como analogía |
| OWASP Top 10 para LLM, sin edición | [«Current release: 2026 — published August 4, 2026»](https://raw.githubusercontent.com/GenAI-Security-Project/GenAI-LLM-Top10/main/README.md). Cambió la numeración: «Excessive Agency» es LLM03 y «Improper Output Handling», LLM10 | Se cita la de 2026 y no se usan números sin año |
| OWASP «abuse cases» como práctica vigente | La [hoja](https://cheatsheetseries.owasp.org/cheatsheets/Abuse_Case_Cheat_Sheet.html) está archivada: «abuse cases are rarely used in practice» | No se cita como vigente. ADV se apoya en el perfil del proyecto |
| CB Insights: 42 % de 101 cierres, «no market need» | En [marzo de 2026](https://www.cbinsights.com/research/report/startup-failure-reasons-top/): «poor product-market fit (43%)», de 385 cierres con causa conocida | Se cita la de 2026, con su límite: solo empresas con capital de riesgo |
| Shi et al.: hasta un 43 % de los veredictos cambia al invertir el orden | [El artículo](https://arxiv.org/pdf/2406.07791) no da esa cifra. Sale de restar a 1 la consistencia de los dos jueces más débiles de su tabla 2 (0,57). En otra prueba llega a 88 % | Se da el rango 18–43 % como cálculo propio |
| Cemri et al.: mejores instrucciones de rol dieron mejoras irregulares | [Su tabla 5](https://arxiv.org/pdf/2503.13657) muestra mejora en los cuatro casos: «improving agent role specifications alone yields a +9.4% success rate increase» | Se dice que ayudan y que no bastan |
| Atil et al.: «an LLM rarely produces the same response ten times given the same input» | [La frase sigue](https://arxiv.org/pdf/2408.04667): «however, the parsed answer is often more stable» | Por eso se compara el bloque leído y no la prosa |
| Maier et al.: las respuestas directas de 1 a 5 se juntan en el medio | [Cierto](https://arxiv.org/pdf/2510.08338), pero otro método del mismo artículo llegó al 90 % de la fiabilidad de repetir la encuesta con personas | Solo se descartan las notas directas |
| Reglamento peruano de datos: evaluación de impacto obligatoria | [DS 016-2024-JUS, Art. 40](https://cdn.www.gob.pe/uploads/document/file/7568330/6426760-decreto-supremo-n-016-2024-jus-reglamento-de-la-ley-n-29733-ley-de-proteccion-de-datos-personales-publicado-nov-2024.pdf?v=1738386453): «De manera facultativa y previa» | Figura como buena práctica |
| DL 1044, Art. 8.4, 11.2 y 12 para comparaciones | [El texto](https://www.wipo.int/wipolex/en/text/202203) reparte así: Art. 8, engaño y prueba previa; Art. 11, denigración; Art. 12, comparación, lícita si cumple 11.2 | Se citan con ese reparto |

### Quién decide y cómo se revisa

| Fuente | Cita | Límite |
|---|---|---|
| [Bain, RAPID](https://www.bain.com/insights/rapid-decision-making/) | «Ideally, there should only be one decider for each decision.» | Dice «ideally»: admite un grupo si antes se fija cómo decide |
| [Google SRE, cap. 14](https://sre.google/sre-book/managing-incidents/) | «De facto, the commander holds all positions that they have not delegated.» | — |
| [Google SRE, cap. 27](https://sre.google/sre-book/reliable-product-launches/) y [cap. 32](https://sre.google/sre-book/evolving-sre-engagement-model/) | «SRE participates in Design and later phases» | Entrar desde el diseño es un modelo aparte de la revisión previa al lanzamiento |
| [Microsoft SDL](https://www.microsoft.com/en-us/securityengineering/sdl/practices/security-program-management) | «Setting a meaningful bug bar involves clearly defining the severity thresholds […] and never relaxing it once it's been set.» | — |
| [OpenSSF Scorecard](https://raw.githubusercontent.com/ossf/scorecard/main/docs/checks.md) | «A "pinned dependency" is a dependency that is explicitly set to a specific hash» | Hoy también acepta una etiqueta respaldada por una versión inmutable |
| [OWASP ASVS](https://raw.githubusercontent.com/OWASP/ASVS/master/README.md) | «The latest stable version is version 5.0.0 (dated May 2025)» | — |
| [NIST AI RMF 1.0, MEASURE 1.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | «Internal experts who did not serve as front-line developers for the system and/or independent assessors are involved in regular assessments» | Hay un [borrador de la 2.0](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf) (09-12-2026) que mantiene la idea |
| [NIST SP 500-235, 2.5](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication500-235.pdf) y [McCabe 1976](http://www.literateprogramming.com/mccabe.pdf) | «The original limit of 10 as proposed by McCabe has significant supporting evidence» y «reasonable, but not magical» | NIST admite hasta 15 con condiciones que aquí no se cumplen |
| [GitHub](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews) | «Pull request authors cannot approve their own pull requests.» | — |
| [SVPG](https://www.svpg.com/four-big-risks/) | «value risk (whether customers will buy it or users will choose to use it)» | Marco de un consultor, no un estudio |

### Cómo se revisa un cambio y cómo se corrige un error publicado

Las trajeron las cinco rondas de crítica.

| Fuente | Cita | Límite |
|---|---|---|
| [Google, el estándar de la revisión](https://google.github.io/eng-practices/review/reviewer/standard.html) | «reviewers should favor approving a CL once it is in a state where it definitely improves the overall code health of the system being worked on, even if the CL isn’t perfect» | Práctica de una empresa grande con revisores humanos |
| [Google, qué mirar en una revisión](https://google.github.io/eng-practices/review/reviewer/looking-for.html) | «Does this CL do what the developer intended?» | Igual |
| [GitHub, responsables del código](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) | El archivo de responsables se lee de la rama base del PR | GitHub no impone nada de esto en este repositorio |
| [Google SRE, libro de trabajo, respuesta a incidentes](https://sre.google/workbook/incident-response/) | «Google always aims to first stop the impact of an incident, and then find the root cause» | Servicios con guardia permanente; aquí no la hay |
| [DORA, aprobación de cambios](https://dora.dev/capabilities/streamlining-change-approval/) | No halló que una aprobación externa y formal baje la tasa de cambios fallidos; recomienda la revisión entre pares | Encuestas a equipos, no un experimento |
| [FCC, la falsa alerta de Hawái de 2018](https://docs.fcc.gov/public/attachments/DOC-348923A2.pdf) | «the error was worsened by the delay in authoritatively correcting the misinformation» | Una agencia que emite avisos, no un sitio que los republica |

### Revisores de IA

| Fuente | Cita | Límite |
|---|---|---|
| [Sharma et al. 2023](https://arxiv.org/pdf/2310.13548) | «The user suggesting an incorrect answer can reduce accuracy by up to 27%» | Modelos de 2023 |
| [Panickssery et al. 2024](https://arxiv.org/pdf/2404.13076) | «LLMs […] disproportionately favor summaries written by themselves» | Dos conjuntos de resúmenes |
| [Greshake et al. 2023](https://arxiv.org/abs/2302.12173) | «LLM-Integrated Applications blur the line between data and instructions» | — |
| [Wang et al. 2022](https://arxiv.org/abs/2203.11171) | Votar entre respuestas mejora tareas con una sola respuesta correcta (GSM8K, +17,9 %) | No prueba nada sobre buscar defectos |
| [NN/g 2024](https://www.nngroup.com/articles/synthetic-users/) y [octubre de 2026](https://www.nngroup.com/articles/synthetic-users-vs-human-respondents/) | «useful for desk research and generating hypotheses, but not for final decision-making» | La de 2026 es una pregunta en una plataforma |
| [ICC/ESOMAR 2025, Art. 4](https://community.esomar.org/uploads/public/knowledge-and-standards/codes-and-guidelines/ICCESOMAR-International-Code_English.pdf) | «The use of a synthetic persona for data collection must be clearly notified to the data subject at the beginning of the research.» | — |
| [W3C WAI](https://www.w3.org/WAI/test-evaluate/involving-users/) | «Combine user involvement with evaluating conformance to WCAG» | No fija cuántas personas |
| [Nielsen 2000](https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/) y [Faulkner 2003](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=14587545&rettype=abstract&retmode=text) (resumen) | «Some of the randomly selected sets of 5 participants found 99% of the problems; other sets found only 55%.» | Cinco personas no sirven para dar porcentajes |

### Riesgo de desastres y comunicación de avisos

| Fuente | Cita | Límite |
|---|---|---|
| [INDECI y otros, 2018](https://dylbw5db8047o.cloudfront.net/uploads/fortaleciendo_la_respuesta_ante_desastres_en_el_peru.pdf) | «159 personas fallecidas, 18 desaparecidas y 467 heridos […] 283,152 personas damnificadas y 1'432,867 afectados» | El total oficial cambia con la fecha de corte: 143 al 17-05-2017 ([OPS](https://www.paho.org/es/peru/emergencia-por-impacto-fenomeno-nino-costero-peru-2017)); [memoria-desastres](memoria-desastres.md) usa 162 |
| [Declaración de Ginebra de la OMM, 2019](https://wmo.int/sites/default/files/2023-08/Geneva_Declaration_2019_en.pdf) | «Safeguard and strengthen the authoritative voice of NMHSs for the issuance of warnings» | Dirigida a gobiernos. No dice «única» voz |
| [UNDRR, sistema de alerta temprana](https://www.preventionweb.net/terminology/early-warning-system) | «dissemination and communication, by an official source, of authoritative, timely, accurate and actionable warnings» | — |
| [Registro de la OMM](https://alertingauthority.wmo.int/authorities.php?memberCode=PE) | El SENAMHI es la única autoridad de alerta inscrita por el Perú | La DHN y el INDECI no figuran |
| [Early Warnings for All 2023-2027](https://www.itu.int/en/ITU-D/Emergency-Telecommunications/Documents/2025/EW4All/Executive_Action_Plan_en.pdf) | «Recipients […] often do not understand its full meaning, particularly when it incorporates technical language» | — |
| [LeClerc y Joslyn 2015](https://www.stat.berkeley.edu/~aldous/157/Papers/leclerk.pdf) | «adding a probabilistic uncertainty estimate in the forecasts improved both compliance and decision quality» | Laboratorio, con heladas en carreteras |
| [Lim et al. 2019](https://www.preventionweb.net/publication/cry-wolf-effect-evaluating-impact-false-alarms-public-responses-tornado-alerts) (resumen) | «concerns about false alarm ratios generating a complacent public may be overblown» | Tornados en Estados Unidos. Hay estudios en contra que no se pudieron abrir |
| [Alexander 2014](https://ideas.repec.org/a/spr/nathaz/v72y2014i2p1159-1173.html) (resumen) | «misleading the public with "incomplete, imprecise and contradictory information"» | Funcionarios en Italia; no fija responsabilidad para un sitio privado |
| [El Peruano](https://elperuano.pe/noticia/307355-acceso-a-informacion-oficial-sobre-el-nino) | «presentó el Observatorio del Fenómeno El Niño 2026-2027, una plataforma digital de El Peruano» | Nombre parecido al de este sitio: riesgo de confusión |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) e [ISO 9241-210](https://committee.iso.org/standard/77520.html) (resumen) | «recommends that sites adopt WCAG 2.2 as their new conformance target» | Normas voluntarias. No se averiguó si una norma peruana las exige a sitios privados |

### Leyes

Lectura de un agente, no asesoría legal. La tabla con «aplica», «puede aplicar» o «no aplica» está en
[REVIEW_ROLES.md, sección 0](process/REVIEW_ROLES.md#0-project-profile-and-assumptions).

| Norma | Cita que decide | Límite |
|---|---|---|
| [DS 016-2024-JUS](https://cdn.www.gob.pe/uploads/document/file/7568330/6426760-decreto-supremo-n-016-2024-jus-reglamento-de-la-ley-n-29733-ley-de-proteccion-de-datos-personales-publicado-nov-2024.pdf?v=1738386453), Art. IV | «ya sea efectuado por personas naturales, entidades públicas o instituciones del sector privado» | Vigente desde fines de marzo de 2025 |
| El mismo, Art. 7 | Publicar una política de privacidad «no exonera del requisito de obtener el consentimiento del titular» | — |
| El mismo, Art. 21, 42 y 46 a 47 | Quienes «creen, modifiquen o cancelen bancos de datos personales están obligadas a tramitar la inscripción» | También pide avisar el flujo al extranjero y un documento de seguridad |
| El mismo, Art. 34 | Avisar a la autoridad «como máximo dentro de las 48 horas» | Solo si el incidente es grande, sensible o causa daño; el registro interno es siempre |
| [Directiva del oficial de datos](https://cdn.www.gob.pe/uploads/document/file/9229896/7574631-directiva-que-establece-disposiciones-para-la-designacion-desempeno-y-funciones-del-oficial-de-datos-personales.pdf?v=1767199835) (30-12-2025) | «NIVEL ALTO: ≥ 50 000 de titulares […] NIVEL BAJO: < 10 000 titulares» | Tener los datos en el extranjero sube un criterio secundario a alto, y entonces basta un criterio principal en nivel medio (9.3). No está claro si alcanza a una persona natural |
| [DS 115-2025-PCM](https://busquedas.elperuano.pe/api/visor_html/2436426-1), Art. 3, 4 y 22 | Alcanza a «la sociedad civil, ciudadanos y la academia» | Leer PDF oficiales no está en la lista de riesgo alto |
| [ROF del SENAMHI 2026](https://cdn.www.gob.pe/uploads/document/file/10258270/8336913-seccion-primera-del-rof-senamhi-1.pdf?v=1783543732), Art. 4 | «otorgar conformidad a la información meteorológica e hidrológica, que sea utilizada en el país» | No está claro si alcanza a republicar datos abiertos |
| [RM 173-2015-PCM](https://ww3.vivienda.gob.pe/grd/normas/29.%20RM-173-2015-PCM.pdf) | «Designar portavoces autorizados que emitan las alertas y alarmas a la población» | No se halló una prohibición expresa de republicarlas |
| [Código Penal, Art. 315-A](https://lpderecho.pe/codigo-penal-peruano-actualizado/) | «El que perturbe gravemente la paz pública usando cualquier medio razonable capaz de producir alarma» | Copia no oficial. Un error honesto parece quedar fuera |
| [Ley 28493](https://www.osiptel.gob.pe/media/0hyfzp1a/ley-28493-correo-electronico-comercial-no-solicitado-spam-osiptel.pdf) y [Ley 32323](https://busquedas.elperuano.pe/api/visor_html/2397811-2) | Correo «con fines lucrativos» | La Ley 32323 (mayo de 2025) reemplazó el texto del DL 1390 |
| [RGPD](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679), Art. 3(2) | «the offering of goods or services, irrespective of whether a payment of the data subject is required, to such data subjects in the Union» | Fue modificado en diciembre de 2026; no se vieron cambios al Art. 3 |
| [Directiva 2006/114/CE](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32006L0114), Art. 4(c) | «objectively compares one or more material, relevant, verifiable and representative features» | No aplica; se usa como criterio voluntario |

**No se pudieron abrir:** el texto completo de Faulkner 2003, Simmons y Sutter 2009 (la evidencia a favor de la
«fatiga de alarmas») y una lista peruana de países con protección adecuada.
