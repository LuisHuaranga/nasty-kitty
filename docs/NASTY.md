# Nasty — configuración personal de terminal

Estilo y comportamiento de mi terminal, descritos **sin depender de kitty**, para poder replicarlos en otra terminal o entorno.
Implementación actual: kitty 0.41.1 · GNOME 48 Wayland · Debian. Última actualización: 2026-12-10.

Archivos reales (fuente de verdad hoy):
- `~/.config/kitty/kitty.conf` — opciones y atajos
- `~/.config/kitty/current-theme.conf` — colores (copia del tema verde original: `current-theme.conf.verde.bak`)
- `~/.config/kitty/blur.sh [opacidad] [blur] [brillo]` — aplica opacidad + blur según el entorno
- `~/.config/nasty/nasty-gui.py` (lanzador: `nasty-gui`) + `nasty_es.py` — editor gráfico GTK 4 de las 421 opciones de kitty + blur de GNOME; ayuda «?» (al pasar el ratón) junto al nombre de cada opción en español/inglés, deslizador + cuadro de texto en las numéricas, desplegables para listas cerradas, casillas para listas de varios valores, sugerencias en las abiertas, vista previa de fuentes y **vista previa en vivo de la terminal** (botón «Vista previa»; aproximada), sección «★ Apariencia rápida» (opacidad, blur, colores, fuente, cursor), títulos legibles en español con el nombre técnico debajo y descripción completa (valores posibles con su significado, rango, tipo, defecto, valor actual), búsqueda por descripción, filtro «Solo modificadas», tema claro/oscuro/sistema (preferencias en `prefs.json`); guarda en `kitty.conf` (copia `.gui.bak`). Pestaña «Atajos de teclado»: edita tus `map` (opciones/modo, tecla, acción), añade/quita y personaliza o desactiva (`no_op`) los 126 por defecto. Sin cubrir: `mouse_map`, aliases, `include`, otros archivos de kitty.

---

## 1. Estilo (independiente de la terminal)

| Parámetro | Valor Nasty | En kitty |
|---|---|---|
| Fuente | JetBrainsMono Nerd Font, **11.5** | `font_family`, `font_size` |
| Ligaduras | **activadas** (nunca se desactivan) | `disable_ligatures never` |
| Fondo (color) | `#000000` | `background` |
| Opacidad del fondo | **0.5** | `background_opacity 0.5` |
| Blur (desenfoque) | **50** (sigma) — EXTERNO | ver sección 3 |
| Brillo del fondo desenfocado | **0.7** — EXTERNO | ver sección 3 |
| Texto | `#39ff7a` (verde neón-menta) | `foreground` |
| Cursor | `#39ff7a`, bloque, parpadeo 0.5 s | `cursor`, `cursor_shape block`, `cursor_blink_interval 0.5` |
| Selección | fondo `#083905`, texto `#000000` | `selection_background/foreground` |
| Grosor del texto | reforzado (texto claro sobre fondo oscuro) | `text_composition_strategy legacy` |
| Padding interior | 6 8 6 8 (arriba, der, abajo, izq) | `window_padding_width` |
| Decoración de ventana | ninguna (sin barra de título) | `hide_window_decorations yes` |
| Redimensionado | libre, no por celdas | `resize_in_steps no` |

Paleta ANSI (estilo Homebrew de macOS Terminal):

| 0 negro | 1 rojo | 2 verde | 3 amarillo | 4 azul | 5 magenta | 6 cian | 7 gris claro |
|---|---|---|---|---|---|---|---|
| `#000000` | `#990000` | `#00a600` | `#999900` | `#0000b2` | `#b200b2` | `#00a6b2` | `#bebebe` |

| 8 gris | 9 rojo | 10 verde | 11 amarillo | 12 azul | 13 magenta | 14 cian | 15 blanco |
|---|---|---|---|---|---|---|---|
| `#666666` | `#e50000` | `#00d900` | `#e5e500` | `#0000ff` | `#e500e5` | `#00e5e5` | `#e5e5e5` |

Pestañas: barra **abajo**, separador `" | "`, título `📁 <carpeta>`, pestaña activa en negrita con fondo `#083905` y texto `#eeeeee`, inactivas con texto `#39ff7a` sobre `#000000`.

## 2. Comportamiento (cómo funciona la terminal)

- Shell: `/bin/bash -l` (login). Integración de shell de kitty desactivada.
- Layouts: `splits` (por defecto) y `stack` (una ventana a pantalla completa).
- **Modo líder** con `ctrl+space` (como el prefijo de tmux). En la pestaña activa aparece `⌨ LÍDER`. Cualquier tecla desconocida sale del modo.

| Tras `ctrl+space` | Acción |
|---|---|
| `v` / `h` | split vertical / horizontal (en la carpeta actual) |
| `x` | cerrar ventana |
| `z` | alternar zoom (layout stack) |
| `r` | redimensionar ventana |
| `n` | pestaña nueva (en la carpeta actual) |
| `c` | ver scrollback |
| `p` | hints (abrir URLs, rutas, hashes) |
| `t` | selector de temas |
| `ctrl+space` | envía `ctrl+space` a la app |
| `esc` | salir del modo líder |

Atajos directos: `alt+flechas` moverse entre ventanas · `ctrl+shift+n` pestaña nueva · `ctrl+shift+x` cerrar pestaña · `ctrl+{` / `ctrl+}` pestaña anterior/siguiente · `ctrl+shift+r` recargar config · `ctrl+plus/minus/0` tamaño de fuente.

## 3. Piezas EXTERNAS a la terminal (kitty no las maneja en GNOME)

**Blur** — lo que hay detrás de la terminal se ve desenfocado a través de la transparencia (opacidad < 1). Requiere que la terminal tenga fondo transparente; el desenfoque lo dibuja el compositor/entorno.

GNOME (probado): extensión Blur my Shell (`gnome-shell-extension-blur-my-shell` en apt). Ajustes en dconf `/org/gnome/shell/extensions/blur-my-shell/applications/`:

| Clave | Valor | Por qué |
|---|---|---|
| `blur` | `true` | activa el blur en aplicaciones |
| `whitelist` | `['kitty']` | solo kitty (cambiar al nombre de clase de la nueva terminal) |
| `sigma` | `50` | intensidad (entero, mínimo 1; 0 = sin blur) |
| `brightness` | `0.7` | oscurece el fondo desenfocado para ganar contraste |
| `opacity` | `255` | opacidad del actor de ventana encima del blur |
| `dynamic-opacity` | `false` | **clave**: en `true` el blur desaparece cuando la ventana tiene el foco |

Otros entornos (equivalentes, **sin probar**):
- KDE Plasma: `background_blur 50` en `kitty.conf` (nativo).
- i3 / bspwm + picom: `blur-method = "dual_kawase"; blur-strength = …;` en `picom.conf`.
- Hyprland: bloque `decoration { blur { enabled = true; size; passes } }`.
- Otras terminales con blur propio (comprobar su doc): WezTerm, Alacritty y Ghostty tienen opciones de blur/opacidad, pero siguen dependiendo del compositor.

## 4. Checklist para migrar a otra terminal

1. Instalar la fuente (JetBrainsMono Nerd Font, 11.5) y dejar las ligaduras activadas.
2. Copiar los colores: fondo, texto, cursor, selección y la paleta de 16 colores.
3. Fondo semitransparente: opacidad 0.5.
4. Blur externo: sección 3 (cambiar la `whitelist`/regla al nombre de clase de la nueva terminal).
5. Padding 6/8/6/8, sin decoraciones de ventana, cursor de bloque parpadeando.
6. Pestañas y splits: si la terminal no los tiene, usar **tmux** o **zellij** con prefijo `ctrl+space` y las mismas teclas (`v`, `h`, `x`, `z`, `n`…).
7. Grosor del texto: si se ve más fino que en kitty, subir el peso de fuente (Medium) o ajustar gamma/contraste.

## 5. Por qué está así (decisiones)

- **Opacidad 0.5 + blur 50**: semitransparente con desenfoque muy fuerte (casi solo manchas de color); la legibilidad se apoya en el brillo (0.7) y el color del texto.
- **brillo 0.7**: equilibrio entre fondo visible y contraste (0.45 se veía muy oscuro).
- **`#39ff7a`** en vez de `#00ff00`: más luminoso, se nota más sobre fondos claros.
- **dynamic-opacity false**: ver tabla de la sección 3.
- Se probó un tema blanco (`#f2f2f2`) y se descartó: se prefirió el verde.
