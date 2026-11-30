// Después de «Guardar estado»: si algún correo no salió, la ejecución termina en error con el motivo, para que el
// «Error workflow» de n8n avise. Va en un nodo aparte porque un nodo Code que falla pierde lo que escribió en los datos
// estáticos; los de «Guardar estado», que terminó bien, quedan guardados aunque este falle.
const r = $input.first().json;
if (r.aviso) throw new Error(r.aviso);
return $input.all();
