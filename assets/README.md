# Recursos de marca

Guarda aquí los archivos del logo con estos nombres sugeridos:

| Archivo | Formato recomendado | Uso |
|---|---|---|
| `logo_ers_light.png` | PNG, fondo transparente, ~1200 px de ancho | Logo completo (ERΣ + descriptor) para la interfaz sobre fondo bruma. Letras petróleo y punto escarlata. |
| `logo_ers_dark.png` | PNG, fondo transparente o petróleo, ~1200 px de ancho | Logo completo para fondos oscuros (barra de pestañas, presentaciones). Letras blancas y punto escarlata. |
| `logo_ers_icon.png` | PNG cuadrado, 512×512 o 1024×1024, fondo transparente o petróleo | Monograma ERΣ + punto para el icono de la ventana (Tkinter). |
| `logo_ers.ico` | ICO multirresolución (16, 24, 32, 48, 64, 128 y 256 px) | Icono del ejecutable de Windows y de la barra de tareas. |

## Notas

- Tkinter no lee SVG directamente: para la interfaz usa PNG y para Windows usa ICO. Si solo tienes SVG, se puede convertir a PNG/ICO con Pillow o Inkscape.
- Para el icono no conviene el logo completo con el descriptor: a 16–32 px no se lee. Usa solo el monograma ERΣ con el punto.
- El JPG no es recomendable para logos: no tiene transparencia y agrega artefactos de compresión.
- La versión oscura (letras blancas sobre petróleo) funciona mejor como icono porque contrasta tanto en barras claras como oscuras.
