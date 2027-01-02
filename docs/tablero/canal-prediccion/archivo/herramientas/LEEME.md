# Herramientas para mirar «Ruta de los alimentos»

Todas usan la página servida desde `public/` y un documento en `/tmp/w/esc/<nombre>.json`:

```
mkdir -p /tmp/w/esc && cp public/assets/tablero/cadenas/cadenas.json /tmp/w/esc/hoy.json
(cd public && python3 -m http.server 8792 --bind 127.0.0.1)      # en otra terminal; pararlo al terminar
export NODE_PATH=$(npm root -g)
```

| Orden | Qué hace |
|---|---|
| `node cha.cjs hoy papa/chacra 1366:768 390:844` | Foto de una vista, en `/tmp/w/cha-hoy-papa_chacra-<ancho>.png` |
| `node n27.cjs - largo 1366:768` | «El Niño en 2027» con un camino y un alimento; `OSC=1`, oscuro; `R=nino/arrastre`, otra vista |
| `node arr.cjs hoy pesca 1366:768 390:844` | «Del mar a la gente» con una caja abierta |
| `node basall.cjs hoy` | «Comer lo básico», cada departamento en cuatro anchos: texto cortado o encimado |
| `P=100,150,200 T=1366x768 node u12b.cjs hoy papa` | Qué se sale con la letra más grande |
| `python3 muta.py lista.py tablero-cadenas-dura` | Con `RR=<carpeta del repositorio>`: cambia una línea a la vez y dice si alguna prueba se da cuenta. `lista.py`: `[('dura-dice.js','antes','después'), …]` |
| `node capt27.cjs` | Las doce imágenes de «El Niño en 2027». **Borra las que había en `diseno/capturas/2027/`** |
| `node vid27c.cjs` | La película; después, `ffmpeg -y -i /tmp/w/vid27/v.webm -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart salida.mp4` |
