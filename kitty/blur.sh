#!/bin/bash
# Uso: blur.sh [opacidad] [blur] [brillo]   ej: blur.sh 0.3 3 0.6
# brillo: oscurece el fondo desenfocado (solo GNOME), 1 = sin cambio
OP=${1:-0.3}; BLUR=${2:-3}; BRI=${3:-0.6}
CONF=~/.config/kitty/kitty.conf
sed -i "s/^background_opacity .*/background_opacity $OP/" "$CONF"
case "$XDG_CURRENT_DESKTOP" in
  *GNOME*)
    P=/org/gnome/shell/extensions/blur-my-shell/applications
    dconf write $P/sigma "$BLUR"
    dconf write $P/brightness "$BRI" ;;
  *KDE*)
    grep -q '^background_blur' "$CONF" \
      && sed -i "s/^background_blur .*/background_blur $BLUR/" "$CONF" \
      || echo "background_blur $BLUR" >> "$CONF" ;;
  *) echo "Entorno $XDG_CURRENT_DESKTOP: configura el blur en su compositor (picom, Hyprland...)" ;;
esac
kill -SIGUSR1 $(pidof kitty) 2>/dev/null
