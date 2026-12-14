#!/usr/bin/env python3
"""Nasty · editor gráfico de kitty (GTK 4).

Muestra TODAS las opciones de tu kitty (nombre, tipo, valor, documentación): se leen del propio
kitty con `kitty +runpy`, así siempre coinciden con tu versión. Más un grupo "Externos" con el
blur de GNOME (Blur my Shell, vía dconf).

Guardar edita ~/.config/kitty/kitty.conf EN SITIO (misma línea si la opción ya está; si no, al
final), deja copia en kitty.conf.gui.bak y recarga kitty (SIGUSR1).

Uso:  python3 nasty-gui.py        |  python3 nasty-gui.py --selftest
# ponytail: los atajos (`map ...`) y `include` anidados no se editan aquí; las opciones que se
# repiten (font_features, symbol_map, env...) se editan como una sola línea. Subir el techo si hace falta.
# Antes era tkinter; se pasó a GTK 4 porque python3-tk no se podía instalar (espejo Debian roto)
# y el Tk de uv se cae en este sistema (xcb). GTK ya viene con GNOME.
"""
import json, os, re, shutil, signal, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nasty_es import ES, GROUPS, MAP_ES, MAP_GROUPS, LABELS, EXTRA, VALUES, es_desc, title  # noqa: E402

CONF = os.path.expanduser("~/.config/kitty/kitty.conf")
PREFS = os.path.expanduser("~/.config/nasty/prefs.json")
DCONF = "/org/gnome/shell/extensions/blur-my-shell/applications"
MARK = "# --- nasty-gui: opciones añadidas desde el editor ---"
EXT_GROUP = "ext"

DUMP = r'''
import json
from kitty.options.definition import definition
from kitty.conf.types import Option
out = []
for o in definition.iter_all_options():
    if isinstance(o, Option):
        out.append(dict(name=o.name, group=o.group.name, ctype=o.ctype, choices=list(o.choices or []),
                        default=o.defval_as_string, doc=o.long_text or "", parser=o.parser_func.__name__))
print("@@" + json.dumps(out))
maps = []
for m in definition.iter_all_maps():
    if getattr(m, "only", "") == "macos":
        continue
    maps.append(dict(name=m.name, key=m.key_text, action=m.action_def, group=m.group.name.split(".")[-1],
                     doc=m.short_text or ""))
print("##" + json.dumps(maps))
'''

EXT = [
    dict(name="ext:blur", group=EXT_GROUP, ctype="bool", choices=[], default="no",
         doc="Turns on Blur my Shell's blur for kitty (GNOME extension). Only visible when background_opacity is below 1.",
         doc_es="Activa el desenfoque de Blur my Shell para kitty (extensión de GNOME). Solo se ve si background_opacity es menor que 1."),
    dict(name="ext:sigma", group=EXT_GROUP, ctype="int", choices=[], default="0",
         doc="Blur strength (integer; 0 = no blur). Only visible when background_opacity is below 1.",
         doc_es="Intensidad del desenfoque (entero; 0 = sin blur). Solo se ve si background_opacity es menor que 1."),
    dict(name="ext:brightness", group=EXT_GROUP, ctype="float", choices=[], default="1",
         doc="Brightness of the blurred background (1 = unchanged, lower = darker).",
         doc_es="Brillo del fondo desenfocado (1 = sin cambio, menos = más oscuro)."),
    dict(name="ext:dynamic-opacity", group=EXT_GROUP, ctype="bool", choices=[], default="no",
         doc="Must be 'no': when 'yes' the blur disappears while kitty has focus.",
         doc_es="Debe estar en 'no': en 'yes' el blur desaparece cuando kitty tiene el foco."),
]

TXT = {
    "es": dict(title="Nasty · editor de kitty", search="Buscar opción…", n_opts="{n} opciones",
               restore="Restaurar copia", save="Guardar y recargar kitty", prefs="Preferencias",
               theme="Tema", theme_system="Sistema", theme_light="Claro", theme_dark="Oscuro",
               language="Idioma", help_tip="¿Qué hace esta opción?",
               reset_tip="Volver al valor con el que se abrió", default="def: {d}",
               no_changes="No hay cambios que guardar.", invalid="Valor no válido",
               invalid_d="sigma debe ser entero y brightness un número.", saved="Guardado",
               saved_d="{k} opciones de kitty y {e} externas. Kitty recargado.",
               no_backup="Todavía no hay copia", no_backup_d="Se crea al guardar por primera vez.",
               restore_q="¿Volver al kitty.conf anterior a tu último guardado?", cancel="Cancelar",
               restore_b="Restaurar", doc_head="{n}  ·  {t}  ·  por defecto: {d}", type_text="texto",
               no_doc="(sin documentación)", ext_group="Externos · blur GNOME"),
    "en": dict(title="Nasty · kitty editor", search="Search option…", n_opts="{n} options",
               restore="Restore backup", save="Save and reload kitty", prefs="Preferences",
               theme="Theme", theme_system="System", theme_light="Light", theme_dark="Dark",
               language="Language", help_tip="What does this option do?",
               reset_tip="Back to the value it had when opened", default="default: {d}",
               no_changes="No changes to save.", invalid="Invalid value",
               invalid_d="sigma must be an integer and brightness a number.", saved="Saved",
               saved_d="{k} kitty options and {e} external ones. Kitty reloaded.",
               no_backup="No backup yet", no_backup_d="It is created the first time you save.",
               restore_q="Go back to the kitty.conf from before your last save?", cancel="Cancel",
               restore_b="Restore", doc_head="{n}  ·  {t}  ·  default: {d}", type_text="text",
               no_doc="(no documentation)", ext_group="External · GNOME blur"),
}


TXT["es"].update(g_quick="★ Apariencia rápida", quick_title="Lo que más se cambia",
                 quick_help="Transparencia, blur, colores, fuente y cursor, juntos. Abajo ves el resultado en la vista previa; pasa el ratón por el ? de cada fila para saber qué hace.",
                 d_values="Valores posibles", d_range="Rango habitual", d_type="Tipo", d_default="Por defecto", d_current="Tu valor ahora",
                 t_bool="Sí / No", t_enum="Una opción de la lista", t_multi="Una o varias opciones", t_font="Nombre de fuente",
                 t_path="Ruta de un archivo (o none)", t_color="Color (#rrggbb, #rgb o nombre)", t_number="Número", t_text="Texto",
                 preview="Vista previa", preview_tip="Muestra cómo se verá kitty con tus valores, aunque no los hayas guardado",
                 preview_note="Aproximada: el blur, las fuentes y las pestañas pueden diferir un poco de kitty real.", pick_file="Elegir archivo…", maps_title="Tus atajos (kitty.conf)", maps_defaults="Atajos por defecto de kitty (solo lectura)",
                 maps_help="Cada atajo es: map [opciones] tecla acción. Los modos (como tu modo líder) van en «opciones», p. ej. --mode leader. Para quitar uno por defecto, personalízalo con la acción no_op.",
                 map_flags="opciones / modo", map_key="tecla", map_action="acción", map_add="+ Añadir atajo",
                 map_custom="Personalizar", map_custom_tip="Copia este atajo a los tuyos para poder editarlo",
                 map_disable="Desactivar", map_disable_tip="Añade un atajo tuyo con la acción no_op para anularlo",
                 map_delete="Quitar este atajo", map_added="✓ Añadido a tus atajos (arriba)",
                 map_bad="Atajo incompleto", map_bad_d="Cada atajo necesita tecla y acción (o bórralo).",
                 g_maps="Atajos de teclado", search="Buscar por nombre o descripción…", only_changed="Solo modificadas",
                 only_changed_tip="Muestra solo las opciones que has cambiado y aún no guardaste",
                 discard="Descartar cambios", discard_tip="Deshace todo lo que no has guardado",
                 restore_tip="Vuelve al kitty.conf de antes de tu último guardado",
                 n_unsaved="{n} cambios sin guardar", saved_toast="✓ Guardado: {k} opciones, {m} atajos, {e} externas",
                 no_results="Sin resultados", close_q="Hay cambios sin guardar",
                 close_d="Tienes {n} cambios sin guardar. ¿Qué quieres hacer?",
                 close_discard="Descartar y salir", close_save="Guardar y salir")
TXT["en"].update(g_quick="★ Quick appearance", quick_title="Most changed",
                 quick_help="Transparency, blur, colors, font and cursor, together. The preview below shows the result; hover the ? on each row to see what it does.",
                 d_values="Possible values", d_range="Usual range", d_type="Type", d_default="Default", d_current="Your value now",
                 t_bool="Yes / No", t_enum="One option from the list", t_multi="One or more options", t_font="Font name",
                 t_path="File path (or none)", t_color="Color (#rrggbb, #rgb or name)", t_number="Number", t_text="Text",
                 preview="Preview", preview_tip="Shows how kitty will look with your values, even if you have not saved them",
                 preview_note="Approximate: blur, fonts and tabs may differ slightly from real kitty.", pick_file="Choose file…", maps_title="Your shortcuts (kitty.conf)", maps_defaults="kitty default shortcuts (read-only)",
                 maps_help="Each shortcut is: map [options] key action. Modes (like your leader mode) go in «options», e.g. --mode leader. To remove a default one, customize it with the no_op action.",
                 map_flags="options / mode", map_key="key", map_action="action", map_add="+ Add shortcut",
                 map_custom="Customize", map_custom_tip="Copy this shortcut to yours so you can edit it",
                 map_disable="Disable", map_disable_tip="Adds a shortcut of yours with the no_op action to cancel it",
                 map_delete="Remove this shortcut", map_added="✓ Added to your shortcuts (above)",
                 map_bad="Incomplete shortcut", map_bad_d="Each shortcut needs a key and an action (or delete it).",
                 g_maps="Keyboard shortcuts", search="Search by name or description…", only_changed="Modified only",
                 only_changed_tip="Shows only the options you changed and have not saved yet",
                 discard="Discard changes", discard_tip="Undo everything you have not saved",
                 restore_tip="Go back to the kitty.conf from before your last save",
                 n_unsaved="{n} unsaved changes", saved_toast="✓ Saved: {k} options, {m} shortcuts, {e} external",
                 no_results="No results", close_q="You have unsaved changes",
                 close_d="You have {n} unsaved changes. What do you want to do?",
                 close_discard="Discard and quit", close_save="Save and quit")

# nombre -> (mínimo, máximo, paso, decimales) para el deslizador. kitty no publica rangos; son rangos
# típicos y se amplían solos si el valor actual se sale. Sin entrada = solo cuadro de texto.
RANGES = {
    "background_opacity": (0, 1, 0.01, 2), "background_tint": (0, 1, 0.01, 2), "background_tint_gaps": (0, 1, 0.01, 2),
    "dim_opacity": (0, 1, 0.01, 2), "inactive_text_alpha": (0, 1, 0.01, 2), "window_logo_alpha": (0, 1, 0.01, 2),
    "scrollback_indicator_opacity": (0, 1, 0.01, 2), "background_blur": (0, 100, 1, 0),
    "font_size": (4, 48, 0.5, 1), "cursor_beam_thickness": (0, 10, 0.1, 1), "cursor_underline_thickness": (0, 10, 0.1, 1),
    "cursor_blink_interval": (-1, 5, 0.1, 1), "cursor_stop_blinking_after": (0, 60, 1, 0),
    "cursor_trail": (0, 500, 1, 0), "cursor_trail_start_threshold": (0, 20, 1, 0),
    "scrollback_lines": (-1, 100000, 100, 0), "scrollback_pager_history_size": (0, 1000, 1, 0),
    "wheel_scroll_multiplier": (-20, 20, 0.5, 1), "wheel_scroll_min_lines": (0, 20, 1, 0),
    "touch_scroll_multiplier": (-10, 10, 0.5, 1), "mouse_hide_wait": (-1, 30, 0.5, 1), "click_interval": (-1, 2, 0.1, 1),
    "repaint_delay": (1, 100, 1, 0), "input_delay": (0, 50, 1, 0), "visual_bell_duration": (0, 2, 0.05, 2),
    "initial_window_width": (200, 3000, 10, 0), "initial_window_height": (200, 3000, 10, 0),
    "window_resize_step_cells": (1, 20, 1, 0), "window_resize_step_lines": (1, 20, 1, 0),
    "window_margin_width": (0, 50, 1, 0), "single_window_margin_width": (-1, 50, 1, 0),
    "window_padding_width": (0, 50, 1, 0), "single_window_padding_width": (-1, 50, 1, 0),
    "tab_bar_margin_width": (0, 50, 1, 0), "tab_bar_min_tabs": (1, 10, 1, 0), "tab_title_max_length": (0, 100, 1, 0),
    "update_check_interval": (0, 168, 1, 0), "clipboard_max_size": (0, 2048, 16, 0),
    "confirm_os_window_close": (-1, 10, 1, 0), "underline_exclusion": (0, 10, 0.5, 1),
    "macos_thicken_font": (0, 5, 0.05, 2), "macos_menubar_title_max_length": (0, 100, 1, 0),
    "ext:sigma": (0, 100, 1, 0), "ext:brightness": (0, 1.5, 0.01, 2),
}


def same(a, b):
    """Igualdad numérica si ambos son números ('1.0' == '1'), textual si no."""
    a, b = a.strip(), b.strip()
    try:
        return float(a) == float(b)
    except ValueError:
        return a == b

def desc(o, lang):
    """Texto de ayuda de una opción en el idioma elegido."""
    if lang == "es":
        return o.get("doc_es") or es_desc(o["name"]) or o["doc"] or TXT["es"]["no_doc"]
    if o["doc"]:
        return o["doc"]
    m = re.fullmatch(r"color(\d+)", o["name"])
    return f"Color {m.group(1)} of the 256-color palette." if m else TXT["en"]["no_doc"]


GROUPS_EN = {"fonts": "Fonts", "cursor": "Cursor", "scrollback": "Scrollback", "mouse": "Mouse",
             "mouse.mousemap": "Mouse · actions", "performance": "Performance", "bell": "Bell", "window": "Window",
             "tabbar": "Tab bar", "colors": "Colors", "colors.table": "Colors · 256 table", "advanced": "Advanced",
             "os": "Operating system", "shortcuts": "Shortcuts (options)"}


QUICK = ["background_opacity", "ext:blur", "ext:sigma", "ext:brightness", "foreground", "background", "font_family",
         "font_size", "cursor_shape", "cursor", "window_padding_width", "active_border_color", "tab_bar_style",
         "tab_bar_edge", "text_composition_strategy", "disable_ligatures"]  # lo que más se cambia, juntos y arriba


def option_values(o):
    n = o["name"]
    return list(o["choices"] or ENUMS.get(n) or (MULTI[n][1] if n in MULTI else None) or SUGGEST.get(n) or [])


def kind_text(o, lang):
    n = o["name"]
    k = ("bool" if is_bool(o) else "enum" if (o["choices"] or n in ENUMS) else "multi" if n in MULTI
         else "font" if n in FONT_OPTS else "path" if n in PATH_OPTS else "color" if is_color(o)
         else "number" if n in RANGES else "text")
    return TXT[lang]["t_" + k]


def detail(o, lang, cur=None):
    """Descripción completa: qué hace, valores posibles (con su significado), rango, tipo, por defecto y valor actual."""
    n, T = o["name"], TXT[lang]
    out = [(EXTRA.get(n) or desc(o, "es")) if lang == "es" else desc(o, lang)]
    vals = option_values(o)
    if vals:
        meaning = VALUES.get(n) if lang == "es" else None
        if meaning:
            out.append(T["d_values"] + ":\n" + "\n".join(f"  • {k} — {meaning[k]}" for k in vals if k in meaning))
        else:
            out.append(T["d_values"] + ": " + ", ".join(vals[:40]) + (" …" if len(vals) > 40 else ""))
    if n in RANGES:
        lo, hi = RANGES[n][:2]
        out.append(f"{T['d_range']}: {lo:g} – {hi:g}")
    foot = [f"{T['d_type']}: {kind_text(o, lang)}", f"{T['d_default']}: {o['default'] or '—'}"]
    if cur is not None:
        foot.append(f"{T['d_current']}: {cur or '—'}")
    out.append("   ·   ".join(foot))
    return "\n\n".join(out)


def gname(g, lang):
    if g == "maps":
        return TXT[lang]["g_maps"]
    if g == "quick":
        return TXT[lang]["g_quick"]
    if g == EXT_GROUP:
        return TXT[lang]["ext_group"]
    return GROUPS.get(g, g) if lang == "es" else GROUPS_EN.get(g, g)


def load_prefs():
    try:
        p = json.load(open(PREFS, encoding="utf-8"))
    except (OSError, ValueError):
        p = {}
    return {"theme": p.get("theme", "system") if p.get("theme") in ("system", "light", "dark") else "system",
            "lang": p.get("lang", "es") if p.get("lang") in ("es", "en") else "es",
            "preview": bool(p.get("preview", True))}


def save_prefs(p):
    os.makedirs(os.path.dirname(PREFS), exist_ok=True)
    json.dump(p, open(PREFS, "w", encoding="utf-8"))


def system_is_dark():
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                             capture_output=True, text=True).stdout
    except OSError:
        return False
    return "dark" in out


# ---------- lógica sin interfaz (cubierta por --selftest) ----------
_DUMP_OUT = []


def _dump():
    if not _DUMP_OUT:
        _DUMP_OUT.append(subprocess.run(["kitty", "+runpy", DUMP], capture_output=True, text=True, timeout=30).stdout.splitlines())
    return _DUMP_OUT[0]


def load_options():
    return json.loads(next(l for l in _dump() if l.startswith("@@"))[2:])


def load_default_maps():
    return json.loads(next(l for l in _dump() if l.startswith("##"))[2:])


FONT_OPTS = {"font_family": ("monospace",), "bold_font": ("auto",), "italic_font": ("auto",),
             "bold_italic_font": ("auto",)}  # opción -> valores especiales de kitty que no son una familia
_FONTS = []


def mono_fonts():
    """Familias monoespaciadas instaladas (fontconfig). Vacío si fc-list no existe."""
    if not _FONTS:
        try:
            out = subprocess.run(["fc-list", "--format", "%{family[0]}\\n", ":spacing=100"],
                                 capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        _FONTS.append(sorted({l.strip() for l in out.splitlines() if l.strip() and "Emoji" not in l}))
    return _FONTS[0]


def font_parse(v, specials=()):
    """Valor de kitty -> nombre de familia (o valor especial), o None si lleva más parámetros (style=, etc.)."""
    v = v.strip()
    if v in specials:
        return v
    m = re.fullmatch(r'family="([^"]+)"', v) or re.fullmatch(r"family=(\S+)", v)
    if m:
        return m.group(1)
    return None if "=" in v or not v else v


def font_value(name, specials=()):
    return name if name in specials else f'family="{name}"'


# --- tipos de valor: qué widget usa cada opción (el nombre del parser interno de kitty dice el tipo) ---
BOOL_EXTRA = {"clear_all_mouse_actions", "clear_all_shortcuts"}   # sí/no, pero con parser propio
COLOR_PARSERS = {"to_color", "to_color_or_none", "cursor_text_color", "titlebar_color", "macos_titlebar_color"}
POS9 = ["top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right"]
TAB_STYLES = ["normal", "bold", "italic", "bold-italic"]
# lista cerrada: solo estos valores son válidos (los valores de la documentación de kitty)
ENUMS = {
    "cursor_shape": ["block", "beam", "underline"],
    "cursor_shape_unfocused": ["block", "beam", "underline", "hollow", "unchanged"],
    "disable_ligatures": ["never", "always", "cursor"],
    "url_style": ["none", "straight", "double", "curly", "dotted", "dashed"],
    "tab_bar_edge": ["top", "bottom"],
    "tab_bar_style": ["fade", "slant", "separator", "powerline", "custom", "hidden"],
    "tab_bar_align": ["left", "center", "right"],
    "tab_switch_strategy": ["previous", "left", "right", "last"],
    "tab_powerline_style": ["angled", "slanted", "round"],
    "active_tab_font_style": TAB_STYLES, "inactive_tab_font_style": TAB_STYLES,
    "window_logo_position": POS9, "placement_strategy": POS9,
    "background_image_layout": ["tiled", "mirror-tiled", "scaled", "clamped", "centered", "cscaled"],
    "hide_window_decorations": ["no", "yes", "titlebar-only", "titlebar-and-corners"],
    "allow_hyperlinks": ["yes", "no", "ask"],
    "allow_cloning": ["ask", "yes", "no"],
    "allow_remote_control": ["no", "yes", "password", "socket-only", "socket"],
    "terminfo_type": ["path", "direct", "none"],
    "linux_display_server": ["auto", "x11", "wayland"],
    "macos_show_window_title_in": ["all", "window", "menubar", "none"],
    "macos_colorspace": ["srgb", "default", "displayp3"],
    "macos_option_as_alt": ["no", "yes", "left", "right", "both"],
}
# valor libre, pero con sugerencias (cuadro de texto + menú ▾)
SUGGEST = {
    "copy_on_select": ["no", "clipboard"],
    "text_composition_strategy": ["platform", "legacy"],
    "notify_on_cmd_finish": ["never", "unfocused", "invisible", "always"],
    "wayland_titlebar_color": ["system", "background"],
    "macos_titlebar_color": ["system", "light", "dark", "background"],
    "cursor_text_color": ["background"],
    "kitty_mod": ["ctrl+shift", "ctrl+alt", "alt", "super", "ctrl+shift+alt"],
}
SUGGEST.update({"term": ["xterm-kitty", "xterm-256color"], "open_url_with": ["default"],
                "command_on_bell": ["none"], "listen_on": ["none"]})
PATH_OPTS = {"bell_path", "window_logo_path", "background_image", "startup_session"}  # texto + botón de elegir archivo


def shells():
    try:
        found = [l.strip() for l in open("/etc/shells", encoding="utf-8") if l.strip() and not l.startswith("#")]
    except OSError:
        found = []
    return ["."] + [x for x in dict.fromkeys(found) if os.path.exists(x)]


def editors():
    return ["."] + [e for e in ("nvim", "vim", "nano", "micro", "hx", "emacs", "code") if shutil.which(e)]


def bell_themes():
    dirs = ("/usr/share/sounds", os.path.expanduser("~/.local/share/sounds"))
    names = {d for base in dirs if os.path.isdir(base) for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))}
    return ["__custom"] + sorted(names)


SUGGEST_DYN = {"shell": shells, "editor": editors, "linux_bell_theme": bell_themes}  # se calculan al abrir
# varios valores a la vez (casillas): opción -> (separador, valores posibles, valor que significa "todos")
MULTI = {
    "enabled_layouts": (",", ["fat", "grid", "horizontal", "splits", "stack", "tall", "vertical"], "*"),
    "paste_actions": (",", ["quote-urls-at-prompt", "replace-dangerous-control-codes", "replace-newline", "confirm",
                           "confirm-if-large", "filter", "no-op"], None),
    "clone_source_strategies": (",", ["venv", "conda", "env_var", "path"], None),
    "clipboard_control": (" ", ["write-clipboard", "read-clipboard", "write-primary", "read-primary",
                               "read-clipboard-ask", "read-primary-ask"], None),
    "shell_integration": (" ", ["disabled", "no-rc", "no-cursor", "no-title", "no-cwd", "no-prompt-mark",
                               "no-complete", "no-sudo"], None),
    "url_prefixes": (" ", ["file", "ftp", "ftps", "gemini", "git", "gopher", "http", "https", "irc", "ircs",
                          "kitty", "mailto", "news", "sftp", "ssh"], None),
}


def is_bool(o):
    return o["ctype"] == "bool" or o.get("parser") == "to_bool" or o["name"] in BOOL_EXTRA


def is_color(o):
    return (o["ctype"].startswith("color") or o.get("parser") in COLOR_PARSERS
            or bool(re.fullmatch(r"#[0-9a-fA-F]{3,8}", o["default"])))


def multi_parse(n, v):
    """Valor de kitty -> conjunto de elementos marcados."""
    _, items, allv = MULTI[n]
    v = v.strip()
    if allv and v in (allv, "all"):
        return set(items)
    if n == "shell_integration" and v == "enabled":
        return set()
    return {t for t in re.split(r"[,\s]+", v) if t}


def multi_value(n, chosen):
    """Elementos marcados (en orden) -> valor de kitty; None si esa combinación no es válida (vacía)."""
    sep, items, allv = MULTI[n]
    if not chosen:
        return "enabled" if n == "shell_integration" else None
    if n == "shell_integration" and "disabled" in chosen:
        return "disabled"
    if allv and len(chosen) == len(items):
        return allv
    return sep.join(chosen)


VALUE_FLAGS = ("--mode", "--new-mode", "--on-unknown", "--on-action", "--when-focus-on")
MAP_RE = re.compile(r"^map\s+(.*)$")


def split_map(rest):
    """'--mode leader v launch x' -> ('--mode leader', 'v', 'launch x'). El resto se conserva tal cual."""
    flags = []
    rest = rest.strip()
    while rest.startswith("--"):
        tok = rest.split(None, 1)[0]
        rest = rest[len(tok):].strip()
        flags.append(tok)
        if "=" not in tok and tok in VALUE_FLAGS and rest:
            val = rest.split(None, 1)[0]
            rest = rest[len(val):].strip()
            flags.append(val)
    parts = rest.split(None, 1)
    return " ".join(flags), (parts[0] if parts else ""), (parts[1].strip() if len(parts) > 1 else "")


def parse_maps(text):
    """Líneas `map` de kitty.conf, en orden: [(opciones, tecla, acción)]."""
    return [split_map(m.group(1)) for l in text.splitlines() if (m := MAP_RE.match(l))]


def map_ok(flags, key, action):
    """Un atajo necesita tecla y acción; salvo `--new-mode`, que abre un modo y no lleva acción."""
    return bool(key.strip()) and (bool(action.strip()) or "--new-mode" in flags)


def map_line(flags, key, action):
    return " ".join(x for x in (f"map {flags}".strip(), key, action) if x)


def apply_maps(text, items):
    """items: lista de dict(flags, key, action, orig, deleted). Los primeros len(orig) items corresponden, en orden,
    a las líneas `map` del archivo: se reescriben, se borran o se dejan; los nuevos van al final bajo MARK."""
    lines, idx, out = text.splitlines(), 0, []
    for l in lines:
        if MAP_RE.match(l):
            it = items[idx]
            idx += 1
            if it["deleted"]:
                continue
            cur = (it["flags"].strip(), it["key"].strip(), it["action"].strip())
            out.append(l if it["orig"] == cur else map_line(*cur))
        else:
            out.append(l)
    new = [map_line(it["flags"].strip(), it["key"].strip(), it["action"].strip())
           for it in items[idx:] if not it["deleted"] and map_ok(it["flags"], it["key"], it["action"])]
    if new:
        if MARK not in text:
            out += ["", MARK]
        out += new
    return "\n".join(out) + "\n"


def read_conf(path, names, out=None):
    """name -> valor (el último gana), siguiendo `include`."""
    out = {} if out is None else out
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return out
    for l in lines:
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        k, v = (re.split(r"\s+", l, maxsplit=1) + [""])[:2]
        if k == "include":
            read_conf(os.path.join(os.path.dirname(path), os.path.expanduser(v.strip())), names, out)
        elif k in names:
            out[k] = v.strip()
    return out


def apply_changes(text, changes):
    """Reemplaza la línea de cada opción si existe; las que no, al final bajo MARK."""
    lines, done = text.splitlines(), set()
    for i, l in enumerate(lines):
        m = re.match(r"^(\S+)\s+", l)
        if m and m.group(1) in changes and m.group(1) not in done:
            lines[i] = f"{m.group(1)} {changes[m.group(1)]}"
            done.add(m.group(1))
    extra = [f"{k} {v}" for k, v in changes.items() if k not in done]
    if extra:
        if MARK not in text:
            lines += ["", MARK]
        lines += extra
    return "\n".join(lines) + "\n"


def norm(o, v):
    if is_bool(o):
        return "yes" if v.lower() in ("yes", "true", "y") else "no"
    return v


def ext_read(o):
    key = o["name"][4:]
    try:
        v = subprocess.run(["dconf", "read", f"{DCONF}/{key}"], capture_output=True, text=True).stdout.strip()
    except OSError:
        v = ""
    if not v:
        return o["default"]
    if v in ("true", "false"):
        return "yes" if v == "true" else "no"
    return str(round(float(v), 3)) if o["ctype"] == "float" else v


def ext_write(name, v):
    key = name[4:]
    val = {"yes": "true", "no": "false"}.get(v, v)
    if key == "sigma":
        val = str(int(val))          # el esquema solo acepta enteros
    elif key == "brightness":
        val = str(float(val))
    subprocess.run(["dconf", "write", f"{DCONF}/{key}", val], check=True)


def reload_kitty():
    for pid in subprocess.run(["pidof", "kitty"], capture_output=True, text=True).stdout.split():
        try:
            os.kill(int(pid), signal.SIGUSR1)
        except OSError:
            pass


def selftest():
    import tempfile
    t = "a 1\n# c\nb 2\n"
    r = apply_changes(t, {"a": "9", "z": "5"})
    assert "a 9\n" in r and "z 5" in r and r.count(MARK) == 1, r
    r2 = apply_changes(r, {"z": "6", "y": "1"})
    assert r2.count(MARK) == 1 and "z 6" in r2 and "z 5" not in r2 and "y 1" in r2, r2
    d = tempfile.mkdtemp()
    open(d + "/k.conf", "w").write("a 1\ninclude t.conf\n")
    open(d + "/t.conf", "w").write("a 2\nb 3\n")
    assert read_conf(d + "/k.conf", {"a", "b"}) == {"a": "2", "b": "3"}
    opts = load_options()
    assert len(opts) > 300 and any(o["name"] == "background_opacity" for o in opts)
    names = {o["name"] for o in opts}
    assert set(ES) <= names, f"nombres de ES que no existen en kitty: {set(ES) - names}"
    sin_es = [o["name"] for o in opts if o["doc"] and not es_desc(o["name"])]
    assert not sin_es, f"opciones documentadas sin descripción en español: {sin_es}"
    assert all(es_desc(n) for n in names if re.fullmatch(r"color\d+", n))
    assert all(o["group"] in GROUPS for o in opts), {o["group"] for o in opts} - set(GROUPS)
    assert desc(EXT[1], "es") != desc(EXT[1], "en")
    assert set(RANGES) - {"ext:sigma", "ext:brightness"} <= names, set(RANGES) - names
    assert all(lo < hi and st > 0 for lo, hi, st, _ in RANGES.values())
    assert same("1.0", "1") and not same("0.5", "0.6") and same("yes", "yes") and not same("yes", "no")
    t = "a 1\nmap ctrl+a new_tab\nmap --mode leader v launch --location=vsplit\nb 2\n"
    assert parse_maps(t) == [("", "ctrl+a", "new_tab"), ("--mode leader", "v", "launch --location=vsplit")], parse_maps(t)
    assert split_map("--new-mode leader --on-unknown end --on-action end ctrl+space") == ("--new-mode leader --on-unknown end --on-action end", "ctrl+space", "")
    it = [dict(flags="", key="ctrl+a", action="close_tab", orig=("", "ctrl+a", "new_tab"), deleted=False),
          dict(flags="--mode leader", key="v", action="x", orig=("--mode leader", "v", "launch --location=vsplit"), deleted=True),
          dict(flags="", key="f1", action="new_window", orig=None, deleted=False),
          dict(flags="", key="", action="", orig=None, deleted=False)]
    r = apply_maps(t, it)
    assert "map ctrl+a close_tab" in r and "vsplit" not in r and "map f1 new_window" in r and r.count(MARK) == 1 and r.count("map ") == 2, r
    assert map_ok("--new-mode m", "f2", "") and map_ok("", "f2", "new_tab") and not map_ok("", "f2", "") and not map_ok("", "", "x")
    nm = apply_maps("a 1\n", [dict(flags="--new-mode m", key="f2", action="", orig=None, deleted=False)])
    assert "map --new-mode m f2" in nm, nm
    unchanged = [dict(flags=f, key=k, action=a, orig=(f, k, a), deleted=False) for f, k, a in parse_maps(t)]
    assert apply_maps(t, unchanged) == t, "sin cambios el archivo debe quedar idéntico"
    real = open(CONF, encoding="utf-8").read() if os.path.exists(CONF) else ""
    assert len(parse_maps(real)) == sum(1 for l in real.splitlines() if MAP_RE.match(l))
    items = [dict(flags=f, key=k, action=a, orig=(f, k, a), deleted=False) for f, k, a in parse_maps(real)]
    assert apply_maps(real, items) == real if real.endswith("\n") else True, "kitty.conf real debe quedar idéntico sin cambios"
    dm = load_default_maps()
    dnames = {d["name"] for d in dm}
    assert set(MAP_ES) <= dnames, set(MAP_ES) - dnames
    sin = [d["name"] for d in dm if d["name"] not in MAP_ES]
    assert not sin, f"atajos por defecto sin descripción en español: {sin}"
    assert all(d["group"] in MAP_GROUPS for d in dm)
    assert font_parse('family="JetBrainsMono Nerd Font"') == "JetBrainsMono Nerd Font"
    assert font_parse("monospace", ("monospace",)) == "monospace" and font_parse("auto", ("auto",)) == "auto"
    assert font_parse("DejaVu Sans Mono") == "DejaVu Sans Mono"
    assert font_parse('family="A" style="Bold"') is None and font_parse("") is None
    assert font_value("X Y") == 'family="X Y"' and font_value("auto", ("auto",)) == "auto"
    assert set(FONT_OPTS) <= names
    assert not shutil.which("fc-list") or mono_fonts(), "fc-list existe pero mono_fonts() salió vacío"
    by = {o["name"]: o for o in opts}
    for tabla in (ENUMS, SUGGEST, MULTI):
        assert set(tabla) <= names, set(tabla) - names
    for n, items in ENUMS.items():
        assert by[n]["default"] in items, f"{n}: el valor por defecto {by[n]['default']!r} no está en mi lista {items}"
    for n, (sep, items, allv) in MULTI.items():
        d = multi_parse(n, by[n]["default"])
        assert d <= set(items), f"{n}: por defecto {d - set(items)} fuera de mi lista"
        val = multi_value(n, [i for i in items if i in d])
        assert val is not None and multi_parse(n, val) == d, f"{n}: ida y vuelta del valor por defecto falla ({val!r})"
    assert set(SUGGEST_DYN) | PATH_OPTS <= names and all(f()[0] in (".", "__custom") for f in SUGGEST_DYN.values())
    assert shells()[0] == "." and len(shells()) > 1, shells()
    assert multi_value("paste_actions", []) is None and multi_value("shell_integration", []) == "enabled"
    assert multi_value("shell_integration", ["no-rc", "disabled"]) == "disabled"
    assert multi_value("enabled_layouts", MULTI["enabled_layouts"][1]) == "*"
    bools = {o["name"] for o in opts if is_bool(o)}
    assert {"detect_urls", "enable_audio_bell", "sync_to_monitor", "focus_follows_mouse"} <= bools and len(bools) >= 25, len(bools)
    sin = [o["name"] for o in opts if o["default"] in ("yes", "no") and not is_bool(o)
           and o["name"] not in ENUMS and o["name"] not in SUGGEST and not o["choices"]]
    assert not sin, f"opciones sí/no sin interruptor: {sin}"
    import xml.etree.ElementTree as ET
    dflt = lambda n: by[n]["default"] if n in by else ""
    over = lambda **kw: (lambda n, m={k.replace("ext_", "ext:"): v for k, v in kw.items()}: m.get(n, dflt(n)))
    css = pv_css(dflt)
    assert "rgba(0,0,0,1.00)" in css and "monospace" in css and "blur" not in css, css
    g2 = over(cursor_shape="beam", background_opacity="0.3", ext_blur="yes", ext_sigma="8", ext_brightness="0.7",
              background="#102030", tab_bar_style="powerline", window_padding_width="6 8 6 8", font_size="13")
    assert "rgba(16,32,48,0.30)" in pv_css(g2) and "blur(8px) brightness(0.70)" in pv_css(g2) and "13.0pt" in pv_css(g2)
    assert "▏" in pv_main_markup(g2) and "▏" not in pv_main_markup(dflt) and "█" in pv_main_markup(dflt)
    assert pv_edges("6 8 6 8") == "8px 11px 8px 11px" and pv_edges("4") == "5px 5px 5px 5px" and pv_edges("") == "0px 0px 0px 0px"
    assert pv_color("black", "x") == "#000000" and pv_color("#abc", "x") == "#aabbcc" and pv_color("none", "x") == "x"
    assert pv_border_px("0") == 0 and pv_border_px("0.5pt") == 1 and pv_border_px("3px") == 3
    assert pv_tabs_visible(dflt) and not pv_tabs_visible(over(tab_bar_style="hidden")) and not pv_tabs_visible(over(tab_bar_min_tabs="3"))
    for shape in ("block", "beam", "underline"):
        for style in ("fade", "slant", "separator", "powerline", "custom"):
            for lang in ("es", "en"):
                g = over(cursor_shape=shape, tab_bar_style=style, tab_separator='" | "', url_style="curly")
                for mk in (pv_main_markup(g, lang), pv_side_markup(g), pv_tabs_markup(g)):
                    ET.fromstring("<r>" + mk + "</r>")  # markup bien formado (si no, Pango lo rechazaría)
    odd = over(background="rgb(1,2,3)", foreground="none", font_size="abc", window_border_width="x", background_opacity="9",
               active_border_color="none", color1="#12", window_padding_width="a b")
    pv_css(odd), pv_main_markup(odd)  # valores raros no deben romper nada
    ext_names = {e["name"] for e in EXT}
    for tabla, nombre in ((LABELS, "LABELS"), (EXTRA, "EXTRA")):
        assert set(tabla) <= names | ext_names, (nombre, set(tabla) - names - ext_names)
    faltan = [n for n in names if not re.fullmatch(r"color\d+", n) and n not in LABELS]
    assert not faltan, f"opciones sin título en español: {faltan}"
    assert all(title(n) and title(n, "en") for n in names | ext_names)
    assert set(QUICK) <= names | ext_names, set(QUICK) - names - ext_names
    for n, meaning in VALUES.items():
        items = set(option_values(by[n])) | {"*"}
        assert set(meaning) <= items, f"{n}: significado para valores que no existen: {set(meaning) - items}"
    for n in ENUMS:
        assert n in VALUES and set(VALUES[n]) == set(ENUMS[n]), f"{n}: faltan significados de valores"
    for n in MULTI:
        assert set(VALUES[n]) - {"*"} == set(MULTI[n][1]), f"{n}: faltan significados"
    d1 = detail(by["cursor_shape"], "es", "beam")
    assert "bloque relleno" in d1 and "Tu valor ahora: beam" in d1 and "Por defecto: block" in d1, d1
    d2 = detail(by["background_opacity"], "es")
    assert "Rango habitual: 0 – 1" in d2 and "Número" in d2 and "DETRÁS" in d2, d2
    d3 = detail(by["cursor_shape"], "en", "block")
    assert "Possible values: block, beam, underline" in d3 and "Your value now: block" in d3, d3
    print(f"selftest ok: {len(opts)} opciones de kitty, {sum(1 for n in names if es_desc(n))} con español")




# ---------- vista previa (funciones puras: reciben get(nombre)->valor y devuelven CSS / markup) ----------
NAMED = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
         "yellow": "#ffff00", "cyan": "#00ffff", "magenta": "#ff00ff", "gray": "#808080", "grey": "#808080",
         "orange": "#ffa500"}
ANSI_DEFAULT = ["#000000", "#cc0403", "#19cb00", "#cecb00", "#0d73cc", "#cb1ed1", "#0dcdcd", "#dddddd",
                "#767676", "#f2201f", "#23fd00", "#fffd00", "#1a8fff", "#fd28ff", "#14ffff", "#ffffff"]


def pv_color(v, fb):
    """Valor de color de kitty (#rgb, #rrggbb, nombre) -> '#rrggbb'; si no se entiende (none, background…) -> fb."""
    v = (v or "").strip().lower()
    v = NAMED.get(v, v)
    m = re.fullmatch(r"#([0-9a-f]{3})", v)
    if m:
        return "#" + "".join(c * 2 for c in m.group(1))
    m = re.fullmatch(r"#([0-9a-f]{6})(?:[0-9a-f]{2})?", v)
    return "#" + m.group(1) if m else fb


def pv_num(v, fb, lo, hi):
    try:
        return min(hi, max(lo, float(str(v).strip().rstrip("ptx").strip() or fb)))
    except ValueError:
        return fb


def pv_edges(v, unit=1.333):
    """window_padding_width ('6 8 6 8', '6', '4 8'…) -> 'top right bottom left' en px para CSS."""
    n = [pv_num(x, 0, 0, 80) * unit for x in (v or "0").split()[:4]] or [0]
    if len(n) == 1:
        t = r = b = l = n[0]
    elif len(n) == 2:
        t = b = n[0]
        r = l = n[1]
    elif len(n) == 3:
        t, r, b = n
        l = r
    else:
        t, r, b, l = n
    return f"{t:.0f}px {r:.0f}px {b:.0f}px {l:.0f}px"


def pv_font(get):
    fam = font_parse(get("font_family") or "monospace", ("monospace",)) or "monospace"
    return fam.replace('"', ""), pv_num(get("font_size"), 11.0, 4, 48)


def pv_border_px(v):
    """'0.5pt', '2px', '1' -> px (mínimo 1 si es mayor que 0, para que se vea)."""
    v = (v or "0").strip()
    n = pv_num(v, 0, 0, 20)
    px = n if v.endswith("px") else n * 1.333
    return 0 if n == 0 else max(1, round(px))


def pv_css(get):
    fam, size = pv_font(get)
    bg = pv_color(get("background"), "#000000")
    op = pv_num(get("background_opacity"), 1.0, 0, 1)
    r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
    fg = pv_color(get("foreground"), "#dddddd")
    bw = pv_border_px(get("window_border_width"))
    act = pv_color(get("active_border_color"), "transparent") if get("active_border_color").strip() != "none" else "transparent"
    ina = pv_color(get("inactive_border_color"), "#cccccc")
    alpha = pv_num(get("inactive_text_alpha"), 1.0, 0, 1)
    blur = ""
    if get("ext:blur").strip() == "yes" and pv_num(get("ext:sigma"), 0, 0, 100) > 0:
        blur = f"filter: blur({pv_num(get('ext:sigma'), 0, 0, 100):.0f}px) brightness({pv_num(get('ext:brightness'), 1, 0, 1.5):.2f});"
    return (f".pv-backdrop{{{blur}}}"
            f".pv-win{{background-color:rgba({r},{g},{b},{op:.2f});color:{fg};font-family:\"{fam}\",monospace;font-size:{size}pt;}}"
            f".pv-text{{color:{fg};padding:{pv_edges(get('window_padding_width'))};}}"
            f".pv-active{{border:{bw}px solid {act};}}"
            f".pv-inactive{{border:{bw}px solid {ina};}}"
            f".pv-inactive .pv-text{{opacity:{alpha:.2f};}}")


def _sp(txt, fg=None, bg=None, bold=False, ul=None, ulc=None):
    txt = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    a = "".join(f' {k}="{v}"' for k, v in (("foreground", fg), ("background", bg), ("underline", ul),
                                           ("underline_color", ulc), ("weight", "bold" if bold else None)) if v)
    return f"<span{a}>{txt}</span>" if a else txt


def pv_main_markup(get, lang="es"):
    c = [pv_color(get(f"color{i}"), ANSI_DEFAULT[i]) for i in range(16)]
    fg, bg = pv_color(get("foreground"), "#dddddd"), pv_color(get("background"), "#000000")
    prompt = _sp("user@host", c[2], bold=True) + _sp(":", fg) + _sp("~/proyecto", c[4], bold=True) + _sp("$ ", fg)
    sel_bg = pv_color(get("selection_background"), "#fffacd")
    sel_fg = pv_color(get("selection_foreground"), bg)
    url_c = pv_color(get("url_color"), "#0087bd")
    ul = {"none": None, "straight": "single", "double": "double", "curly": "error", "dotted": "single",
          "dashed": "single"}.get(get("url_style").strip(), "single")
    cur = pv_color(get("cursor"), fg)
    cur_t = pv_color(get("cursor_text_color"), bg)
    shape = get("cursor_shape").strip()
    cursor = (_sp("▏", cur) if shape == "beam" else _sp(" ", ulc=cur, ul="single") if shape == "underline"
              else _sp(" ", cur_t, cur))
    pal = lambda lo: "".join(_sp("██", c[i]) for i in range(lo, lo + 8))
    sel_txt = "texto seleccionado" if lang == "es" else "selected text"
    return "\n".join([
        prompt + _sp("ls --color", fg),
        _sp("README.md  ", fg) + _sp("src/", c[4], bold=True) + _sp("  build.sh", c[2]) + _sp("  fotos.zip", c[1]),
        prompt + _sp("git status", fg),
        _sp("  modified:  ", c[1]) + _sp("app.py", fg) + _sp("    new file: ", c[2]) + _sp("ui.py", fg),
        _sp(("Esto es un " if lang == "es" else "This is a ") , fg) + _sp(sel_txt, sel_fg, sel_bg) + _sp(" ...", fg),
        _sp("https://kitty.example/docs", url_c, ul=ul, ulc=url_c) + _sp("  (url)", c[8]),
        pal(0) + "  " + pal(8),
        prompt + cursor,
    ])


def pv_side_markup(get):
    c = [pv_color(get(f"color{i}"), ANSI_DEFAULT[i]) for i in range(16)]
    fg = pv_color(get("foreground"), "#dddddd")
    return "\n".join([_sp("$ ", c[2]) + _sp("nvim notas.md", fg), _sp("~", c[4]), _sp("~", c[4]), _sp("-- INSERT --", c[3], bold=True)])


def pv_tabs_visible(get, ntabs=2):
    return get("tab_bar_style").strip() != "hidden" and ntabs >= pv_num(get("tab_bar_min_tabs"), 2, 1, 99)


def pv_tabs_markup(get):
    """Barra de pestañas (aproximada) como un único texto con colores de fondo por pestaña."""
    afg, abg = pv_color(get("active_tab_foreground"), "#000000"), pv_color(get("active_tab_background"), "#eeeeee")
    ifg, ibg = pv_color(get("inactive_tab_foreground"), "#444444"), pv_color(get("inactive_tab_background"), "#999999")
    style = get("tab_bar_style").strip()
    fs = lambda v: ("bold" in v, "italic" in v)
    ab, ai = fs(get("active_tab_font_style"))
    ib, ii = fs(get("inactive_tab_font_style"))

    def tab(txt, fg, bg, bold, ital):
        return f'<span foreground="{fg}" background="{bg}" weight="{"bold" if bold else "normal"}" style="{"italic" if ital else "normal"}"> {txt} </span>'

    sep = get("tab_separator").strip().strip('"') or " | "
    t1, t2 = tab("1: bash", afg, abg, ab, ai), tab("2: nvim", ifg, ibg, ib, ii)
    if style == "powerline":
        return t1 + f'<span foreground="{abg}" background="{ibg}"></span>' + t2 + f'<span foreground="{ibg}"></span>'
    if style == "slant":
        return f'<span foreground="{abg}">◢</span>' + t1 + f'<span foreground="{abg}">◣</span>' + \
               f'<span foreground="{ibg}">◢</span>' + t2 + f'<span foreground="{ibg}">◣</span>'
    if style == "separator":
        return t1 + _sp(sep, pv_color(get("foreground"), "#dddddd")) + t2
    return t1 + " " + t2  # fade / custom: sin adornos (el desvanecido no se simula)


# ---------- interfaz (GTK 4) ----------
def run_gui(opts):
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk, Gdk, GLib, Gio, Pango

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="pe.partnertech.nasty",
                             flags=Gio.ApplicationFlags.NON_UNIQUE if os.environ.get("NASTY_SMOKE") or os.environ.get("NASTY_SHOT") else Gio.ApplicationFlags.FLAGS_NONE)
            self.opts, self.labels, self.glabels, self.sel, self._closing = opts, {}, {}, 0, False
            self.group_of = {o["name"]: o["group"] for o in opts}
            self.prefs = load_prefs()
            names = {o["name"] for o in opts if not o["name"].startswith("ext:")}
            cur = read_conf(CONF, names)
            self.vals, self.base = {}, {}
            for o in opts:
                n = o["name"]
                v = norm(o, ext_read(o) if n.startswith("ext:") else cur.get(n, o["default"]))
                self.base[n] = self.vals[n] = v
            self.groups = ["quick"] + list(dict.fromkeys(o["group"] for o in opts)) + ["maps"]
            self.by = {o["name"]: o for o in opts}
            self.dmaps = load_default_maps()
            try:
                conf_text = open(CONF, encoding="utf-8").read()
            except OSError:
                conf_text = ""
            self.maps = [dict(flags=f, key=k, action=a, orig=(f, k, a), deleted=False) for f, k, a in parse_maps(conf_text)]
            self.mentries = {}
            self._pv_idle = False

        # --- idioma / tema ---
        def t(self, key, **kw):
            return TXT[self.prefs["lang"]][key].format(**kw)

        def apply_theme(self):
            dark = {"dark": True, "light": False}.get(self.prefs["theme"], None)
            Gtk.Settings.get_default().set_property(
                "gtk-application-prefer-dark-theme", system_is_dark() if dark is None else dark)

        def do_activate(self):
            css = Gtk.CssProvider()
            css.load_from_string(".changed{color:#d97706;font-weight:bold;}.dim{opacity:.55;}"
                                 ".help{opacity:.55;}.help:hover{opacity:1;}"
                                 ".opt-title{font-weight:600;}.tech{font-size:8.5pt;font-family:monospace;}"
                                 ".help-badge{border:1px solid currentColor;border-radius:50%;min-width:15px;min-height:15px;"
                                 "font-size:8pt;font-weight:bold;}"
                                 ".pv-backdrop{background-image:repeating-linear-gradient(45deg,#ff5e62 0px,#ff5e62 24px,"
                                 "#ffd166 24px,#ffd166 48px,#06d6a0 48px,#06d6a0 72px,#118ab2 72px,#118ab2 96px);}"
                                 ".pv-wall{color:white;font-size:20pt;font-weight:bold;}")
            self.pv_provider = Gtk.CssProvider()  # CSS dinámico de la vista previa, se recarga con cada cambio
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.pv_provider,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.win = Gtk.ApplicationWindow(application=self, default_width=1200, default_height=780)
            self.win.connect("close-request", self.on_close)
            for name, accel, cb in (("save", "<Ctrl>s", self.save), ("find", "<Ctrl>f", lambda: self.q.grab_focus())):
                a = Gio.SimpleAction.new(name, None)
                a.connect("activate", lambda *_, cb=cb: cb())
                self.add_action(a)
                self.set_accels_for_action(f"app.{name}", [accel])
            self.apply_theme()
            self.build()
            if os.environ.get("NASTY_SMOKE"):
                GLib.idle_add(self.smoke)
            if os.environ.get("NASTY_SHOT"):  # solo pruebas: NASTY_SHOT=/ruta.png [NASTY_SET="opcion=valor;opcion=valor"]
                if os.environ.get("NASTY_LANG"):
                    self.prefs["lang"] = os.environ["NASTY_LANG"]
                if os.environ.get("NASTY_THEME"):
                    self.prefs["theme"] = os.environ["NASTY_THEME"]
                    self.apply_theme()
                if os.environ.get("NASTY_LANG"):
                    self.build()
                g = os.environ.get("NASTY_GROUP")
                if g in self.groups:
                    self.gl.select_row(self.gl.get_row_at_index(self.groups.index(g)))
                for kv in os.environ.get("NASTY_SET", "").split(";"):
                    if "=" in kv:
                        self.setv(*kv.split("=", 1))
                self.show()
                self.update_preview()
                if os.environ.get("NASTY_DOC") in self.by:  # solo pruebas: muestra la descripción de una opción
                    self.set_doc(self.by[os.environ["NASTY_DOC"]])
                GLib.timeout_add(1800, lambda: (self.shot(os.environ["NASTY_SHOT"]), self.quit(), False)[2])
            self.win.present()

        def shot(self, path):
            w = self.win
            snap = Gtk.Snapshot()
            Gtk.WidgetPaintable.new(w).snapshot(snap, w.get_width(), w.get_height())
            w.get_native().get_renderer().render_texture(snap.to_node(), None).save_to_png(path)
            print("captura:", path, w.get_width(), "x", w.get_height())

        def smoke(self):  # prueba automática: NASTY_SMOKE=1 python3 nasty-gui.py
            try:
                return self._smoke()
            except Exception:  # si algo falla, que no se quede colgada la ventana
                import traceback
                traceback.print_exc()
                os._exit(1)

        def _smoke(self):
            for lang in ("es", "en"):
                self.prefs["lang"] = lang
                self.build()
                for i in range(len(self.groups)):
                    self.sel = i
                    self.show()
                for o in self.opts:
                    self.row(o)
                    desc(o, lang)
            assert self.n_changed() == 0
            ff = next(o for o in self.opts if o["name"] == "font_family")
            w, _ = self.control(ff, self.vals["font_family"])
            assert isinstance(w, Gtk.Box) and isinstance(w.get_first_child(), Gtk.DropDown), "font_family debe ser desplegable"
            assert self.n_changed() == 0, "crear el desplegable no debe contar como cambio"
            dd = w.get_first_child()
            dd.set_selected((dd.get_selected() + 1) % dd.get_model().get_n_items())  # simula elegir otra fuente
            assert self.n_changed() == 1 and self.vals["font_family"].startswith('family="')
            self.discard()
            by = {o["name"]: o for o in self.opts}
            kinds = {}
            for o in self.opts:  # cada opción debe poder crear su control, y crearlo no cuenta como cambio
                w, _ = self.control(o, self.vals[o["name"]])
                kinds[w.get_name()] = kinds.get(w.get_name(), 0) + 1
            assert self.n_changed() == 0, "crear los controles no debe contar como cambio"
            for k in ("switch", "enum", "multi", "combo", "slider", "entry", "font", "path"):
                assert kinds.get(k), f"ningún control de tipo {k}: {kinds}"
            w, _ = self.control(by["cursor_shape"], "block")  # lista cerrada
            w.set_selected((w.get_selected() + 1) % w.get_model().get_n_items())
            assert self.vals["cursor_shape"] in ("beam", "underline") and self.n_changed() == 1
            self.discard()
            w, _ = self.control(by["detect_urls"], self.vals["detect_urls"])  # sí/no que antes era texto
            w.set_active(not w.get_active())
            assert self.n_changed() == 1
            self.discard()
            self.control(by["paste_actions"], self.vals["paste_actions"])  # casillas
            self.checks["filter"].set_active(True)
            assert "filter" in self.vals["paste_actions"] and self.n_changed() == 1
            self.discard()
            self.control(by["clone_source_strategies"], self.vals["clone_source_strategies"])
            for c in list(self.checks.values()):
                c.set_active(False)  # no se puede dejar vacío: la última casilla se queda marcada
            assert self.vals["clone_source_strategies"].strip()
            self.discard()
            _, e = self.control(by["copy_on_select"], "no")  # texto + sugerencias
            e.set_text("clipboard")
            assert self.vals["copy_on_select"] == "clipboard"
            self.discard()
            print("controles por tipo:", dict(sorted(kinds.items())))
            self.setv("cursor_shape", "beam")
            self.update_preview()
            assert "▏" in self.pv_main.get_label(), "la vista previa no refleja cursor_shape"
            self.setv("tab_bar_edge", "top")
            self.update_preview()
            assert self.pv_top.get_visible() and not self.pv_bot.get_visible()
            self.setv("tab_bar_edge", "bottom")
            self.update_preview()
            assert self.pv_bot.get_visible() and not self.pv_top.get_visible()
            self.setv("tab_bar_style", "hidden")
            self.update_preview()
            assert not self.pv_top.get_visible() and not self.pv_bot.get_visible()
            self.pv_btn.set_active(False)
            assert not self.pv_frame.get_visible()
            self.pv_btn.set_active(True)
            assert self.pv_frame.get_visible()
            self.discard()
            self.update_preview()
            self.setv("font_size", "13")
            assert self.n_changed() == 1 and self.save_btn.get_sensitive()
            self.only.set_active(True)
            assert self.count.get_text().startswith("1 "), self.count.get_text()
            self.q.set_text("tamaño")  # búsqueda por descripción
            self.only.set_active(False)
            self.discard()
            assert self.n_changed() == 0 and not self.save_btn.get_sensitive()
            self.q.set_text("transparencia")
            self.show()
            assert any(o["name"] == "background_opacity" for o in self.opts)  # existe y se busca por su descripción
            self.q.set_text("")
            self.sel = self.groups.index("maps")
            self.show()
            assert int(self.count.get_text().split()[0]) > 100, self.count.get_text()  # tus map + los de fábrica
            self.add_map()
            assert self.n_changed() == 0  # una fila en blanco no cuenta como cambio
            self.maps[-1].update(key="ctrl+alt+q", action="close_tab")
            self.refresh()
            assert self.n_changed() == 1
            self.del_map(self.maps[0])
            assert self.n_changed() == 2
            self.discard()
            assert self.n_changed() == 0 and all(it["orig"] is not None and not it["deleted"] for it in self.maps)
            for th in ("light", "dark", "system"):
                self.prefs["theme"] = th
                self.apply_theme()
            print("smoke ok:", len(self.opts), "opciones,", len(self.groups), "grupos, es+en, 3 temas, sliders, filtros, atajos")
            self.quit()
            return False

        # --- construcción de la interfaz (se repite al cambiar de idioma) ---
        def build(self):
            self.labels, self.glabels = {}, {}
            header = Gtk.HeaderBar()
            self.win.set_titlebar(header)
            header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text=self.t("prefs"),
                                           popover=self.prefs_popover()))
            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8,
                           margin_bottom=8, margin_start=8, margin_end=8)
            self.win.set_child(root)
            top = Gtk.Box(spacing=8)
            root.append(top)
            self.q = Gtk.SearchEntry(placeholder_text=self.t("search"), width_chars=34)
            self.q.connect("search-changed", lambda e: self.show())
            self.q.connect("stop-search", lambda e: e.set_text(""))
            top.append(self.q)
            self.only = Gtk.ToggleButton(label=self.t("only_changed"), tooltip_text=self.t("only_changed_tip"))
            self.only.connect("toggled", lambda b: self.show())
            top.append(self.only)
            self.pv_btn = Gtk.ToggleButton(label=self.t("preview"), active=self.prefs["preview"],
                                           tooltip_text=self.t("preview_tip"))
            self.pv_btn.connect("toggled", lambda b: self.toggle_preview(b.get_active()))
            top.append(self.pv_btn)
            self.count = Gtk.Label(css_classes=["dim"])
            top.append(self.count)
            top.append(Gtk.Box(hexpand=True))
            self.status = Gtk.Label()
            top.append(self.status)
            self.discard_btn = Gtk.Button(label=self.t("discard"), tooltip_text=self.t("discard_tip"))
            self.discard_btn.connect("clicked", lambda *_: self.discard())
            top.append(self.discard_btn)
            b = Gtk.Button(label=self.t("restore"), tooltip_text=self.t("restore_tip"))
            b.connect("clicked", lambda *_: self.restore())
            top.append(b)
            self.save_btn = Gtk.Button(label=self.t("save"), tooltip_text="Ctrl+S")
            self.save_btn.add_css_class("suggested-action")
            self.save_btn.connect("clicked", lambda *_: self.save())
            top.append(self.save_btn)

            paned = Gtk.Paned(vexpand=True, position=240)
            outer = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, vexpand=True, position=360)
            outer.set_start_child(paned)
            outer.set_shrink_end_child(True)
            outer.set_resize_end_child(False)
            root.append(outer)
            self.gl = Gtk.ListBox()
            for g in self.groups:
                lab = Gtk.Label(label=gname(g, self.prefs["lang"]), xalign=0, margin_top=5, margin_bottom=5, margin_start=8)
                self.glabels[g] = lab
                self.gl.append(lab)
            self.gl.connect("row-selected", lambda l, r: self.on_group(r))
            paned.set_start_child(Gtk.ScrolledWindow(child=self.gl))
            paned.set_shrink_start_child(False)
            self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, show_separators=True)
            self.rows.set_placeholder(Gtk.Label(label=self.t("no_results"), margin_top=40, css_classes=["dim"]))
            self.sw = Gtk.ScrolledWindow(child=self.rows)
            paned.set_end_child(self.sw)
            self.doc = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD, cursor_visible=False,
                                    left_margin=8, right_margin=8, top_margin=6, bottom_margin=6)
            bottom = Gtk.Paned(position=640)
            self.pv_frame = self.build_preview()
            self.pv_frame.set_visible(self.prefs["preview"])
            bottom.set_start_child(self.pv_frame)
            bottom.set_shrink_start_child(False)
            bottom.set_end_child(Gtk.ScrolledWindow(child=self.doc, min_content_height=120))
            outer.set_end_child(bottom)
            self.gl.select_row(self.gl.get_row_at_index(self.sel))
            self.refresh()

        def on_group(self, row):
            if row is not None:
                self.sel = row.get_index()
            self.show()

        def prefs_popover(self):
            grid = Gtk.Grid(row_spacing=10, column_spacing=12, margin_top=12, margin_bottom=12,
                            margin_start=12, margin_end=12)
            grid.attach(Gtk.Label(label=self.t("theme"), xalign=0), 0, 0, 1, 1)
            themes = ["system", "light", "dark"]
            dd = Gtk.DropDown.new_from_strings([self.t("theme_system"), self.t("theme_light"), self.t("theme_dark")])
            dd.set_selected(themes.index(self.prefs["theme"]))
            dd.connect("notify::selected", lambda d, _p: self.set_pref("theme", themes[d.get_selected()]))
            grid.attach(dd, 1, 0, 1, 1)
            grid.attach(Gtk.Label(label=self.t("language"), xalign=0), 0, 1, 1, 1)
            langs = ["es", "en"]
            dd = Gtk.DropDown.new_from_strings(["Español", "English"])
            dd.set_selected(langs.index(self.prefs["lang"]))
            dd.connect("notify::selected", lambda d, _p: self.set_pref("lang", langs[d.get_selected()]))
            grid.attach(dd, 1, 1, 1, 1)
            return Gtk.Popover(child=grid)

        def set_pref(self, key, val):
            if self.prefs[key] == val:
                return
            self.prefs[key] = val
            save_prefs(self.prefs)
            if key == "theme":
                self.apply_theme()
            else:  # idioma: reconstruye la interfaz (los valores editados se conservan en self.vals)
                GLib.idle_add(lambda: (self.build(), False)[1])

        # --- lista de opciones ---
        def show(self):
            q, only, lang = self.q.get_text().strip().lower(), self.only.get_active(), self.prefs["lang"]
            quick = not (q or only) and self.groups[self.sel] == "quick"
            if quick:
                pool = [self.by[n] for n in QUICK if n in self.by]
            else:
                pool = self.opts if (q or only) else [o for o in self.opts if o["group"] == self.groups[self.sel]]
            ch = set(self.changed_names()) if only else None
            sel = [o for o in pool if (not q or q in o["name"] or q in title(o["name"], "es").lower()
                                       or q in title(o["name"], "en").lower() or q in desc(o, lang).lower())
                   and (not only or o["name"] in ch)]
            while (c := self.rows.get_first_child()):
                self.rows.remove(c)
            self.labels = {}
            self.mentries = {}
            if quick:
                self.rows.append(self.header_row(self.t("quick_title"), None, self.t("quick_help")))
            for o in sel:
                self.rows.append(self.row(o))
            widgets, nmaps = self.map_widgets(q, only, lang)
            for w in widgets:
                self.rows.append(w)
            self.count.set_text(self.t("n_opts", n=len(sel) + nmaps))
            self.sw.get_vadjustment().set_value(0)

        # --- atajos de teclado (map) ---
        def map_changed(self, it):
            if it["deleted"]:
                return True
            cur = (it["flags"].strip(), it["key"].strip(), it["action"].strip())
            return any(cur) if it["orig"] is None else cur != it["orig"]

        def changed_maps(self):
            return [i for i, it in enumerate(self.maps) if self.map_changed(it)]

        def header_row(self, text, button=None, help_text=None):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=12, margin_bottom=4,
                          margin_start=8, margin_end=8)
            hb = Gtk.Box(spacing=8)
            hb.append(Gtk.Label(label=text, xalign=0, hexpand=True, css_classes=["heading"]))
            if button:
                hb.append(button)
            box.append(hb)
            if help_text:
                box.append(Gtk.Label(label=help_text, wrap=True, xalign=0, max_width_chars=110, css_classes=["dim"]))
            return box

        def map_widgets(self, q, only, lang):
            """(filas, cantidad): tus `map` editables + los de fábrica de solo lectura."""
            is_maps = not (q or only) and self.groups[self.sel] == "maps"
            if not (is_maps or q or only):
                return [], 0
            out, n = [], 0
            mine = [it for it in self.maps if not it["deleted"]
                    and (not q or q in f"{it['flags']} {it['key']} {it['action']}".lower())
                    and (not only or self.map_changed(it))]
            if is_maps or mine:
                add = Gtk.Button(label=self.t("map_add"))
                add.connect("clicked", lambda *_: self.add_map())
                out.append(self.header_row(self.t("maps_title"), add if is_maps else None,
                                           self.t("maps_help") if is_maps else None))
            for it in mine:
                out.append(self.map_row(it))
                n += 1
            if (is_maps or q) and not only:
                shown = []
                for d in self.dmaps:
                    text = MAP_ES.get(d["name"], d["doc"]) if lang == "es" else (d["doc"] or d["name"])
                    if not q or q in f"{d['key']} {d['action']} {d['name']} {text}".lower():
                        shown.append((d, text))
                if shown:
                    out.append(self.header_row(self.t("maps_defaults")))
                for d, text in shown:
                    out.append(self.default_map_row(d, text, lang))
                    n += 1
            return out, n

        def map_row(self, it):
            box = Gtk.Box(spacing=8, margin_top=4, margin_bottom=4, margin_start=8, margin_end=8)
            ents = []
            for field, ph, w in (("flags", "map_flags", 28), ("key", "map_key", 16), ("action", "map_action", 36)):
                e = Gtk.Entry(text=it[field], placeholder_text=self.t(ph), width_chars=w, hexpand=(field == "action"))
                e.connect("changed", lambda e, f=field: self.edit_map(it, f, e.get_text()))
                box.append(e)
                ents.append(e)
            d = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=self.t("map_delete"))
            d.connect("clicked", lambda *_: self.del_map(it))
            box.append(d)
            self.mentries[id(it)] = ents
            self.mark_map(it)
            return box

        def default_map_row(self, d, text, lang):
            box = Gtk.Box(spacing=10, margin_top=3, margin_bottom=3, margin_start=8, margin_end=8)
            box.append(Gtk.Label(label=d["key"], xalign=0, width_chars=26, css_classes=["monospace"]))
            cat = MAP_GROUPS.get(d["group"], d["group"]) if lang == "es" else d["group"]
            box.append(Gtk.Label(label=f"{d['action']}  ·  {text}  [{cat}]", xalign=0, hexpand=True, wrap=True,
                                 max_width_chars=80))
            b = Gtk.Button(label=self.t("map_custom"), tooltip_text=self.t("map_custom_tip"))
            b.connect("clicked", lambda *_: self.add_map_from(d["key"], d["action"]))
            box.append(b)
            b = Gtk.Button(label=self.t("map_disable"), tooltip_text=self.t("map_disable_tip"))
            b.connect("clicked", lambda *_: self.add_map_from(d["key"], "no_op"))
            box.append(b)
            return box

        def mark_map(self, it):
            for e in self.mentries.get(id(it), []):
                (e.add_css_class if self.map_changed(it) else e.remove_css_class)("changed")

        def edit_map(self, it, field, text):
            it[field] = text
            self.mark_map(it)
            self.refresh()

        def add_map(self):
            self.maps.append(dict(flags="", key="", action="", orig=None, deleted=False))
            self.show()

        def add_map_from(self, key, action):
            self.maps.append(dict(flags="", key=key, action=action, orig=None, deleted=False))
            self.show()
            self.refresh(self.t("map_added"))
            GLib.timeout_add_seconds(4, lambda: (self.refresh(), False)[1])

        def del_map(self, it):
            if it["orig"] is None:
                self.maps.remove(it)
            else:
                it["deleted"] = True
            self.show()
            self.refresh()

        def control(self, o, v):
            """Widget de edición según el tipo: interruptor, lista, casillas, texto+sugerencias, deslizador o texto."""
            n = o["name"]
            if is_bool(o):
                w = Gtk.Switch(active=(v == "yes"), valign=Gtk.Align.CENTER)
                w.connect("notify::active", lambda s, _p: self.setv(n, "yes" if s.get_active() else "no"))
                w.set_name("switch")
                return w, None
            if n in FONT_OPTS and mono_fonts():
                fam = font_parse(v, FONT_OPTS[n])
                if fam is not None:
                    box = self.font_picker(n, fam)
                    box.set_name("font")
                    return box, None
            items = o["choices"] or ENUMS.get(n)
            if items:  # lista cerrada; si el valor actual no está en ella (p. ej. 'true'), se conserva arriba
                items = list(items)
                if v not in items:
                    items.insert(0, v)
                w = Gtk.DropDown.new_from_strings(items)
                w.set_selected(items.index(v))
                w.connect("notify::selected", lambda d, _p, ch=items: self.setv(n, ch[d.get_selected()]))
                w.set_name("enum")
                return w, None
            if n in MULTI:
                w = self.check_list(n, v)
                w.set_name("multi")
                return w, None
            if n in PATH_OPTS:
                box, e = self.combo_entry(n, v, ["none"])
                pick = Gtk.Button(icon_name="document-open-symbolic", tooltip_text=self.t("pick_file"))
                pick.connect("clicked", lambda *_: self.pick_file(e))
                box.append(pick)
                box.set_name("path")
                return box, e
            sug = SUGGEST.get(n) or (SUGGEST_DYN[n]() if n in SUGGEST_DYN else None) \
                or (["none"] if o.get("parser") == "to_color_or_none" else None)
            if sug:
                box, e = self.combo_entry(n, v, sug)
                box.set_name("combo")
                return box, e
            rng = RANGES.get(n)
            try:
                cur = float(v)
            except ValueError:
                cur = None
            if rng and cur is not None:
                lo, hi, step, dec = rng
                lo, hi = min(lo, cur), max(hi, cur)  # si el valor actual se sale del rango típico, se amplía
                adj = Gtk.Adjustment(value=cur, lower=lo, upper=hi, step_increment=step, page_increment=step * 10)
                sc = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj, digits=dec,
                               draw_value=False, width_request=240, valign=Gtk.Align.CENTER)
                en = Gtk.Entry(text=v, width_chars=8, max_width_chars=10)
                busy = [False]

                def fmt(x):
                    return f"{x:.{dec}f}".rstrip("0").rstrip(".") if dec else str(int(round(x)))

                def on_scale(s):
                    if busy[0]:
                        return
                    busy[0] = True
                    txt = fmt(s.get_value())
                    en.set_text(txt)
                    busy[0] = False
                    self.setv(n, txt)

                def on_entry(e):
                    if busy[0]:
                        return
                    self.setv(n, e.get_text())
                    try:
                        x = float(e.get_text())
                    except ValueError:
                        return
                    busy[0] = True
                    adj.set_value(x)  # fuera de rango la barra se queda en el extremo; el texto manda
                    busy[0] = False

                sc.connect("value-changed", on_scale)
                en.connect("changed", on_entry)
                box = Gtk.Box(spacing=8)
                box.append(sc)
                box.append(en)
                box.set_name("slider")
                return box, None
            w = Gtk.Entry(text=v, width_chars=38)
            w.connect("changed", lambda e: self.setv(n, e.get_text()))
            w.set_name("entry")
            return w, w

        def pick_file(self, entry):
            dlg = Gtk.FileDialog()

            def done(d, res):
                try:
                    entry.set_text(d.open_finish(res).get_path())
                except GLib.Error:  # el usuario canceló
                    pass

            dlg.open(self.win, None, done)

        def combo_entry(self, n, v, items):
            """Cuadro de texto libre + menú ▾ con valores sugeridos."""
            e = Gtk.Entry(text=v, width_chars=30)
            e.connect("changed", lambda e: self.setv(n, e.get_text()))
            lb = Gtk.ListBox()
            for it in items:
                lb.append(Gtk.Label(label=it, xalign=0, margin_top=4, margin_bottom=4, margin_start=8, margin_end=8))
            pop = Gtk.Popover(child=lb)
            lb.connect("row-activated", lambda l, r: (e.set_text(items[r.get_index()]), pop.popdown()))
            box = Gtk.Box(spacing=4)
            box.append(e)
            box.append(Gtk.MenuButton(icon_name="pan-down-symbolic", popover=pop, tooltip_text=", ".join(items)))
            return box, e

        def check_list(self, n, v):
            """Botón con una lista de casillas para opciones que aceptan varios valores a la vez."""
            sep, items, allv = MULTI[n]
            sel = multi_parse(n, v)
            items = items + sorted(t for t in sel if t not in items)  # valores desconocidos ya presentes se conservan
            mb = Gtk.MenuButton(label=v, always_show_arrow=True, width_request=300)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=8, margin_bottom=8,
                          margin_start=10, margin_end=10)
            checks = {}

            def toggled(cb):
                chosen = [i for i in items if checks[i].get_active()]
                val = multi_value(n, chosen)
                if val is None:  # no se admite vacío: la última casilla no se puede quitar
                    cb.set_active(True)
                    return
                mb.set_label(val)
                self.setv(n, val)

            for i in items:
                cb = Gtk.CheckButton(label=i, active=(i in sel))
                cb.connect("toggled", toggled)
                checks[i] = cb
                col.append(cb)
            mb.set_popover(Gtk.Popover(child=col))
            self.checks = checks  # (solo para la prueba automática)
            return mb

        def font_picker(self, n, fam):
            """Lista desplegable con buscador de fuentes monoespaciadas + vista previa con la fuente elegida."""
            sp = FONT_OPTS[n]
            names = list(sp) + [f for f in mono_fonts() if f not in sp]
            if fam not in names:  # la que ya tienes configurada no se pierde aunque fontconfig no la vea mono
                names.insert(len(sp), fam)
            dd = Gtk.DropDown.new_from_strings(names)
            dd.set_enable_search(True)
            dd.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
            dd.set_selected(names.index(fam))
            dd.set_size_request(260, -1)
            prev = Gtk.Label(label="AaBbCc 0O 1lI {}[]() => != -> ~/", xalign=0, hexpand=True)

            def show_font(name):
                at = Pango.AttrList()
                at.insert(Pango.attr_family_new("monospace" if name in sp else name))
                prev.set_attributes(at)

            def on_pick(d, _p):
                name = names[d.get_selected()]
                show_font(name)
                self.setv(n, font_value(name, sp))

            show_font(fam)
            dd.connect("notify::selected", on_pick)
            box = Gtk.Box(spacing=10)
            box.append(dd)
            box.append(prev)
            return box

        def row(self, o):
            n, v = o["name"], self.vals[o["name"]]
            box = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4, margin_start=8, margin_end=8)
            nb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            nb.set_size_request(370, -1)
            first = Gtk.Box(spacing=6)
            lab = Gtk.Label(label=title(n, self.prefs["lang"]), xalign=0, wrap=True, max_width_chars=34,
                            css_classes=["opt-title"])
            first.append(lab)
            self.labels[n] = lab
            qm = Gtk.Label(label="?", valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER,
                           css_classes=["help", "help-badge"], has_tooltip=True)
            qm.set_cursor_from_name("help")
            qm.connect("query-tooltip", lambda w, x, y, kb, tip, o=o: self.fill_tip(tip, o))
            first.append(qm)
            nb.append(first)
            nb.append(Gtk.Label(label=n.replace("ext:", "blur-my-shell · "), xalign=0, css_classes=["dim", "tech"]))
            box.append(nb)
            w, entry = self.control(o, v)
            box.append(w)
            if entry is not None and is_color(o):
                cb = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog())
                rgba = Gdk.RGBA()
                if rgba.parse(v):
                    cb.set_rgba(rgba)
                cb.connect("notify::rgba", lambda b, _p, e=entry: e.set_text(
                    "#%02x%02x%02x" % tuple(round(x * 255) for x in (b.get_rgba().red, b.get_rgba().green, b.get_rgba().blue))))
                box.append(cb)
            rb = Gtk.Button(label="↺", tooltip_text=self.t("reset_tip"))
            rb.connect("clicked", lambda *_: self.reset(n))
            box.append(rb)
            box.append(Gtk.Label(label=self.t("default", d=o["default"]), xalign=0, max_width_chars=26,
                                 ellipsize=3, css_classes=["dim"]))
            m = Gtk.EventControllerMotion()
            m.connect("enter", lambda c, x, y, o=o: self.set_doc(o))
            box.add_controller(m)
            self.mark(n)
            return box

        def fill_tip(self, tip, o):
            text = detail(o, self.prefs["lang"], self.vals[o["name"]])
            if len(text) > 1800:
                text = text[:1800].rstrip() + "…"
            lang = self.prefs["lang"]
            tip.set_custom(Gtk.Label(label=f"{title(o['name'], lang)}\n\n{text}", wrap=True, xalign=0,
                                     max_width_chars=70, margin_top=4, margin_bottom=4))
            return True

        def set_doc(self, o):
            lang = self.prefs["lang"]
            self.doc.get_buffer().set_text(f"{title(o['name'], lang)}  ·  {o['name']}\n\n"
                                           f"{detail(o, lang, self.vals[o['name']])}")

        # --- estado de cambios ---
        def setv(self, n, v):
            self.vals[n] = v
            self.mark(n)
            self.refresh()

        def mark(self, n):
            lab = self.labels.get(n)
            if lab:
                (lab.remove_css_class if same(self.vals[n], self.base[n]) else lab.add_css_class)("changed")

        def changed(self):
            k, e = {}, {}
            for o in self.opts:
                n, v = o["name"], self.vals[o["name"]].strip()
                if v and not same(v, self.base[n]):
                    (e if n.startswith("ext:") else k)[n] = v
            return k, e

        def changed_names(self):
            k, e = self.changed()
            return list(k) + list(e) + [f"map:{i}" for i in self.changed_maps()]

        def n_changed(self):
            return len(self.changed_names())

        # --- vista previa ---
        def build_preview(self):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_end=8)
            head = Gtk.Box(spacing=10)
            head.append(Gtk.Label(label=self.t("preview"), xalign=0, css_classes=["heading"]))
            head.append(Gtk.Label(label=self.t("preview_note"), xalign=0, css_classes=["dim"], ellipsize=3, hexpand=True))
            box.append(head)
            ov = Gtk.Overlay()
            back = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["pv-backdrop"], overflow=Gtk.Overflow.HIDDEN)
            back.set_size_request(600, 200)
            for txt in ("Fondo de escritorio", "Desktop wallpaper", "ABCDEFG 0123456789"):
                back.append(Gtk.Label(label=txt, css_classes=["pv-wall"], xalign=0.1))
            ov.set_child(back)
            win = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["pv-win"], margin_top=10, margin_bottom=10,
                          margin_start=14, margin_end=14, overflow=Gtk.Overflow.HIDDEN)
            self.pv_top = Gtk.Label(use_markup=True, xalign=0)
            self.pv_bot = Gtk.Label(use_markup=True, xalign=0)
            panes = Gtk.Box(vexpand=True)
            left = Gtk.Box(css_classes=["pv-active"], hexpand=True, overflow=Gtk.Overflow.HIDDEN)
            self.pv_main = Gtk.Label(use_markup=True, xalign=0, yalign=0, css_classes=["pv-text"])
            left.append(self.pv_main)
            right = Gtk.Box(css_classes=["pv-inactive"], overflow=Gtk.Overflow.HIDDEN)
            self.pv_side = Gtk.Label(use_markup=True, xalign=0, yalign=0, css_classes=["pv-text"])
            right.append(self.pv_side)
            panes.append(left)
            panes.append(right)
            for w in (self.pv_top, panes, self.pv_bot):
                win.append(w)
            ov.add_overlay(win)
            ov.set_measure_overlay(win, True)  # si la fuente es grande, la vista previa crece (y se desplaza)
            box.append(Gtk.ScrolledWindow(child=ov, vexpand=True, min_content_height=225, propagate_natural_height=False))
            self.update_preview()
            return box

        def update_preview(self):
            get = lambda n: self.vals.get(n, "")
            lang = self.prefs["lang"]
            self.pv_provider.load_from_string(pv_css(get))
            self.pv_main.set_markup(pv_main_markup(get, lang))
            self.pv_side.set_markup(pv_side_markup(get))
            tabs = pv_tabs_markup(get)
            vis, edge = pv_tabs_visible(get), get("tab_bar_edge").strip()
            for lab, show in ((self.pv_top, vis and edge != "bottom"), (self.pv_bot, vis and edge == "bottom")):
                lab.set_markup(tabs)
                lab.set_visible(show)

        def schedule_preview(self):
            if getattr(self, "pv_main", None) is None or self._pv_idle:
                return
            self._pv_idle = True

            def run():
                self._pv_idle = False
                self.update_preview()
                return False

            GLib.idle_add(run)

        def toggle_preview(self, on):
            self.prefs["preview"] = on
            save_prefs(self.prefs)
            self.pv_frame.set_visible(on)

        def refresh(self, toast=None):
            names = self.changed_names()
            n = len(names)
            self.save_btn.set_sensitive(n > 0)
            self.discard_btn.set_sensitive(n > 0)
            self.win.set_title(("● " if n else "") + self.t("title"))
            self.status.set_text(toast or (self.t("n_unsaved", n=n) if n else ""))
            dirty = {self.group_of.get(x, "maps") for x in names} | ({"quick"} if set(names) & set(QUICK) else set())
            for g, lab in self.glabels.items():
                lab.set_text(("● " if g in dirty else "") + gname(g, self.prefs["lang"]))
            self.schedule_preview()

        def reset(self, n):
            adj = self.sw.get_vadjustment()
            pos = adj.get_value()
            self.vals[n] = self.base[n]
            self.show()
            self.refresh()
            GLib.idle_add(lambda: (adj.set_value(pos), False)[1])

        def discard(self):
            self.vals = dict(self.base)
            self.maps = [it for it in self.maps if it["orig"] is not None]
            for it in self.maps:
                it["deleted"] = False
                it["flags"], it["key"], it["action"] = it["orig"]
            self.show()
            self.refresh()

        # --- guardar / restaurar / cerrar ---
        def info(self, msg, detail=""):
            Gtk.AlertDialog(message=msg, detail=detail).show(self.win)

        def save(self):
            k, e = self.changed()
            cm = self.changed_maps()
            if not (k or e or cm):
                self.refresh(self.t("no_changes"))
                return False
            if any(not it["deleted"] and self.map_changed(it) and not map_ok(it["flags"], it["key"], it["action"])
                   for it in self.maps):
                self.info(self.t("map_bad"), self.t("map_bad_d"))
                return False
            try:
                if "ext:sigma" in e:
                    int(e["ext:sigma"])
                if "ext:brightness" in e:
                    float(e["ext:brightness"])
            except ValueError:
                self.info(self.t("invalid"), self.t("invalid_d"))
                return False
            if k or cm:
                shutil.copy2(CONF, CONF + ".gui.bak")
                with open(CONF, encoding="utf-8") as f:
                    text = f.read()
                if k:
                    text = apply_changes(text, k)
                if cm:
                    text = apply_maps(text, self.maps)
                with open(CONF, "w", encoding="utf-8") as f:
                    f.write(text)
            for n, v in e.items():
                ext_write(n, v)
            reload_kitty()
            for n in {**k, **e}:
                self.base[n] = self.vals[n].strip()
                self.mark(n)
            if cm:
                self.maps = [it for it in self.maps if not it["deleted"] and map_ok(it["flags"], it["key"], it["action"])]
                for it in self.maps:
                    it["orig"] = (it["flags"].strip(), it["key"].strip(), it["action"].strip())
                self.show()
            self.refresh(self.t("saved_toast", k=len(k), m=len(cm), e=len(e)))
            GLib.timeout_add_seconds(4, lambda: (self.refresh(), False)[1])
            return True

        def restore(self):
            if not os.path.exists(CONF + ".gui.bak"):
                return self.info(self.t("no_backup"), self.t("no_backup_d"))
            d = Gtk.AlertDialog(message=self.t("restore_q"))
            d.set_buttons([self.t("cancel"), self.t("restore_b")])
            d.set_cancel_button(0)
            d.choose(self.win, None, self.do_restore)

        def do_restore(self, dlg, res):
            try:
                if dlg.choose_finish(res) != 1:
                    return
            except GLib.Error:
                return
            shutil.copy2(CONF + ".gui.bak", CONF)
            reload_kitty()
            os.execv(sys.executable, [sys.executable] + sys.argv)  # reabre con los valores restaurados

        def on_close(self, win):
            if self._closing or self.n_changed() == 0:
                return False
            d = Gtk.AlertDialog(message=self.t("close_q"), detail=self.t("close_d", n=self.n_changed()))
            d.set_buttons([self.t("cancel"), self.t("close_discard"), self.t("close_save")])
            d.set_cancel_button(0)
            d.choose(self.win, None, self.on_close_answer)
            return True  # bloquea el cierre hasta que el usuario decida

        def on_close_answer(self, dlg, res):
            try:
                i = dlg.choose_finish(res)
            except GLib.Error:
                return
            if i == 2 and not self.save():
                return
            if i in (1, 2):
                self._closing = True
                self.win.close()

    return App().run([sys.argv[0]])


def main():
    if "--selftest" in sys.argv:
        return selftest()
    sys.exit(run_gui((EXT if shutil.which("dconf") else []) + load_options()))


if __name__ == "__main__":
    main()
