return lotesDe($input.first().json.filas.filter((f) => f.causa_origen === 'pendiente')).map((json) => ({ json }));
