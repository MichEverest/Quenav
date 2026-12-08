<p align="center">
  <img src="data/logo.png" alt="Quenav" width="420">
</p>

# Quenav

Un dock flotante de **vidrio líquido** para Linux. Se esconde en el borde inferior
de la pantalla y aparece al acercar el cursor. Su borde superior se eleva como una
gota de agua bajo el ratón, y el panel refracta lo que hay detrás, al estilo del
nuevo diseño de Apple.

- Muestra tus apps ancladas y las que tienes abiertas.
- Clic para abrir, minimizar o restaurar; clic derecho para anclar, abrir otra ventana o cerrar.
- Arrastra los iconos para reordenarlos.
- Animaciones fluidas a 60 fps y sin consumo de CPU en reposo.

Probado en Linux Mint (Cinnamon). Debería funcionar en cualquier escritorio X11
con compositor (efectos de transparencia activados).

---

## Instalación (usuarios)

**1. Instala las dependencias** (Linux Mint / Ubuntu / Debian):

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 wmctrl
```

**2. Descarga Quenav** y entra en la carpeta:

```bash
git clone <url-de-este-repositorio> Quenav
cd Quenav
```

**3. Ejecuta el instalador:**

```bash
./install.sh
```

Esto añade **Quenav** (con su icono) al menú de aplicaciones y hace que arranque
solo cada vez que inicies sesión. Para abrirlo ahora mismo, búscalo en el menú o reinicia sesión.

Luego **lleva el cursor al borde inferior de la pantalla** y el dock aparecerá.

> No muevas ni borres la carpeta de Quenav después de instalarlo: el acceso del
> menú apunta a ella. Si la mueves, vuelve a ejecutar `./install.sh`.

### Desinstalar

```bash
./install.sh --remove
```

Quita el acceso del menú, el arranque automático y el icono. Después puedes borrar la
carpeta y, si quieres, tu configuración en `~/.config/quenav/`.

### Problemas comunes

- **El dock se ve con fondo negro:** activa los efectos de escritorio/compositor
  de tu sistema (en Cinnamon vienen activados por defecto).
- **Queda encima del panel de Cinnamon:** mueve el panel de Cinnamon a otro borde
  o ponlo en ocultación automática.

---

## Desarrolladores

### Ejecutar desde el código

```bash
python3 main.py        # o: python3 -m quenav
```

No necesita instalar nada más allá de las dependencias de arriba. Opcional:
`gir1.2-gtklayershell-0.1` para Wayland (wlroots/KDE).

### Tests

```bash
python3 -m unittest discover -s tests -t .
```

### Estructura

```
install.sh      instalador (menú, autoinicio e icono)
main.py         lanzador: python3 main.py
quenav/
  app.py        arranque: versiones de GI y bucle de GTK
  config.py     DockSettings (valores por defecto) y ConfigStore (persistencia, migración)
  apps/         AppEntry, lectura de archivos .desktop, lanzador
  core/         animación (Tween, Follow, Animator) y geometría del panel
  dock/         estado del dock: iconos, modelo (orden/anclado), layout, arrastre
  render/       estilos, captura del fondo, sombra, vidrio, tooltips, pintor, búfer de frame
  system/       X11/Wayland/layer-shell y gestor de ventanas (Wnck, wmctrl)
  ui/           ventana del dock, auto-ocultar, menú contextual
data/           plantilla .desktop, logo e iconos de la app
tests/          tests unitarios
```

### Configuración

`~/.config/quenav/config.json` solo guarda lo que difiere de los valores por
defecto de `DockSettings` ([quenav/config.py](quenav/config.py)). Ejemplo:

```json
{
  "version": 2,
  "dock": { "reveal_distance": 100, "bulge_amplitude": 12 },
  "apps": [
    { "id": "firefox", "name": "Firefox", "desktop": "firefox.desktop", "pinned": true }
  ]
}
```

Cada app admite `id`, `name`, `icon` (ruta, nombre de icono del tema o un glifo
de 1–2 caracteres), `color`, `command`, `desktop`, `wm_class` y `pinned`.

El aspecto visual (tinte, brillo, refracción, sombra, tooltips, menú) está todo
en [quenav/render/style.py](quenav/render/style.py).

### Notas de rendimiento

El dock está optimizado para no perder frames. Antes de cambiar el render, ten
en cuenta lo siguiente:

- **Sin recortes (`clip`) de forma curva en el vidrio.** Cada capa es un relleno o
  un trazo de una forma insertada (`shape(cr, inset)`); combinar un clip curvo
  con cada capa multiplicaba el coste.
- **El frame se compone en memoria** (`render/framebuffer.py`) y se envía en una
  sola copia: en X11 con glamor, muchas operaciones pequeñas sobre la ventana
  cuestan más en el servidor que todo el frame en pixman.
- **Cachés en reposo:** con el dock quieto, la refracción, el reflejo especular y
  los tooltips salen de imágenes precalculadas; solo la silueta de la ola se
  dibuja de nuevo cada frame.
- **Nada pesado dentro de un frame:** la captura del fondo se hace mientras el
  dock sigue oculto, y las cachés se construyen en tareas pequeñas y espaciadas.

---

## Redes

- YouTube: [@Mitsnightw](https://www.youtube.com/@Mitsnightw)
