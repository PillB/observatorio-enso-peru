const c = $('Configuración').first().json;
return [{ json: comprobarPedido(c.desde, c.hasta) }];
