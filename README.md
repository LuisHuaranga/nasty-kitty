# Nasty · editor gráfico de kitty

Editor gráfico (GTK 4) para la configuración de [kitty](https://sw.kovidgoyal.net/kitty/), con **vista previa en vivo**,
ayuda en español/inglés y el blur de GNOME incluido. Nació como la configuración personal «Nasty»
(terminal transparente con efecto cristal) y creció hasta ser un editor completo.

![Apariencia rápida](docs/rapida.png)

## Qué hace
- **Las 421 opciones de kitty**, leídas del propio kitty (`kitty +runpy`): siempre coinciden con tu versión.
- **Vista previa en vivo** de la terminal (colores, fuente, cursor, relleno, pestañas, bordes, transparencia y blur), sin guardar.
- **Controles según el tipo de valor:** interruptores, listas cerradas, casillas para listas de varios valores,
  deslizador + cuadro de texto en las numéricas, selector de color, selector de fuente con vista previa y selector de archivo.
- **★ Apariencia rápida:** opacidad, blur, colores, fuente y cursor juntos.
- **Ayuda en español** (títulos legibles, explicación, valores posibles con su significado, rango, tipo y valor por defecto);
  en inglés se usa la documentación original de kitty.
- **Atajos de teclado (`map`)**: edita los tuyos y personaliza o desactiva (`no_op`) los 126 de fábrica.
- **Blur de GNOME** (extensión *Blur my Shell*) configurable desde el mismo editor.
- Tema claro/oscuro/sistema, búsqueda por nombre o descripción, filtro «solo modificadas», `Ctrl+S`, aviso al cerrar con cambios.

![Fuentes y descripción](docs/fuentes.png)

## Requisitos
- kitty ≥ 0.36 (probado con 0.41.1), Python 3 con PyGObject y GTK 4 (`python3-gi`, `gir1.2-gtk-4.0`), `fontconfig`.
- Opcional, solo para el blur en GNOME: `dconf` y la extensión [Blur my Shell](https://extensions.gnome.org/extension/3193/blur-my-shell/).
- Probado en Debian 13, GNOME 48 (Wayland).

## Instalación
```bash
mkdir -p ~/.config/nasty ~/.local/bin
cp nasty-gui.py nasty_es.py ~/.config/nasty/
cp bin/nasty-gui ~/.local/bin/ && chmod +x ~/.local/bin/nasty-gui
nasty-gui
```
`kitty/` contiene mi configuración de ejemplo (`kitty.conf`, tema y `blur.sh`); es opcional.

## Cómo guarda (seguridad)
Al guardar edita tu `~/.config/kitty/kitty.conf` **en su sitio** (misma línea si la opción ya existía; si no, al final) y deja una
copia en `kitty.conf.gui.bak`. «Restaurar copia» vuelve a ella. Después recarga kitty (`SIGUSR1`).
Las preferencias del editor (tema, idioma) van en `~/.config/nasty/prefs.json`.

## Pruebas
```bash
python3 nasty-gui.py --selftest                 # lógica pura, sin ventana
NASTY_SMOKE=1 python3 nasty-gui.py              # abre la ventana, recorre todo y se cierra
```
El selftest comprueba, entre otras cosas, que cada lista cerrada contiene el valor por defecto de kitty, que cada opción tiene
título y descripción en español, y que reescribir tu `kitty.conf` sin cambios lo deja idéntico.

## Límites conocidos
- La vista previa es **aproximada** (el blur lo dibuja GTK, no GNOME; el estilo de pestañas `fade` no se simula).
- No edita aún las acciones de ratón (`mouse_map`), `action_alias`, `kitten_alias` ni otros archivos de kitty (`ssh.conf`, `open-actions.conf`…).
- Las explicaciones ampliadas cubren ~44 opciones; el resto tiene un resumen de una línea más tipo, rango y valores.

La especificación portable del estilo «Nasty» (para replicarlo en otra terminal) está en [`docs/NASTY.md`](docs/NASTY.md).

## Licencia
MIT — ver [LICENSE](LICENSE).
