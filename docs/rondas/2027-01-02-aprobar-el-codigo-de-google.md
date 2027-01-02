# 2027-01-02 · Google solo corre el código que se aprobó

Desde el cambio de esta madrugada, cada vuelta iba a correr lo último de `main`. Quien pudiera cambiar `main` podía cambiar lo que corre en el proyecto de Google y llevarse la clave. Se pidió un paso de aprobación antes de que nadie lo instalara.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Quién puede cambiar `main`: la cuenta del repositorio y todo programa con su permiso. La rama no tiene protección, y los commits firmados son de esas mismas cuentas | Sin prueba: es una lectura |
| R1 | Los lectores cambian de 2 a 37 veces por día: aprobar cada cambio no es posible; aprobar el conjunto, cuando convenga, sí | Sin prueba: es una medida |
| R2 | Qué ya había: Google Cloud Run guarda variables que solo cambia quien manda en el proyecto | `test_ninguna_cuenta_del_programa_puede_aprobar` |
| R3 | Rutas, abajo | `test_lo_que_entra_a_main_no_corre_hasta_que_se_aprueba` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `ENSO_APROBADO`, en `tablero_nube.py` y en `instala.sh` | `test_tablero_nube.py`, `test_tablero_instala_nube.py` |
| R6 | Once defectos puestos a propósito. Nueve se detectan; los otros dos, bajar `main` o usar lo bajado, no cambian qué corre por separado, y juntos sí se detectan | Las mismas |
| R7 | El contenedor entero baja de GitHub un commit aprobado y lo corre | `nube/tablero/prueba.sh`, en `tablero-nube.yml` |
| R8 | La línea de la guía y la que muestra el instalador son la misma | `test_corre_lo_que_se_instalo_y_dice_como_aprobar_otro` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Exigir commits firmados, o unidos por un PR | Los firman las mismas cuentas de las que hay que protegerse |
| Aprobar en GitHub, con un entorno protegido | Un toque desde el teléfono, pero quien entre a la cuenta de GitHub también aprueba |
| Exigir solo que las pruebas pasen | Comprueba errores, no quién lo mandó: las pruebas se cambian en `main` |
| Volver a instalar con cada cambio | Seguro, pero arma el contenedor y hace el ensayo entero: unos 10 minutos |
| **El commit aprobado, en una variable de Google** | Elegida: una línea que no corre nada del repositorio, y solo puede quien tiene la cuenta de Google |

1. Se aprueba una rama o un número cortado, y después apunta a otro código. Fixed: solo vale el número entero (`test_solo_vale_un_commit_entero`).
2. El aprobado desaparece de GitHub, o GitHub no contesta. Fixed: corre el de la instalación y lo dice (`test_un_commit_que_no_existe_no_corre_otro_en_su_lugar`).
3. El instalador se baja de `main` y corre con los permisos de quien lo pega. Fixed: la línea de la guía lleva el commit (`test_la_guia_instala_un_commit_y_no_lo_ultimo`).
4. Se aprueba sin mirar. Gap: el paso da la ocasión y el enlace a lo que cambia; no mira por nadie.
5. GitHub entrega por esta dirección también commits de copias ajenas del repositorio. Gap: la guía pide comprobar que esté en `main`; la página de comparación lo avisa.

## Compensaciones

- **T1130.** Un lector corregido ya no llega solo a estas lecturas: espera a que se apruebe. Mientras tanto corre el de antes. Reemplaza lo que decía T1088.
- **T1131.** La aprobación cubre lo que corre en Google. Las lecturas de GitHub y las páginas siguen lo que haya en `main`; para eso hace falta proteger la rama, que es un ajuste del repositorio.
