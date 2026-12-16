# Configuration

fetch is configured through `~/.config/feh3D/config`. If the file doesn't exist, all fields are shown in the default order.

## Fields

List field names one per line to show them, in the order you want. Comment out or remove fields to hide them. If a config file exists, only the fields listed in it are shown.

```
os
host
kernel
uptime
packages
shell
display
wm
theme
icons
font
cursor
terminal
cpu
gpu
memory
swap
disk
ip
battery
locale
colors
```

All fields are optional. You can reorder them however you want.

## Separators

Add `---` on its own line to insert a blank line between groups of fields:

```
os
host
kernel
---
cpu
gpu
memory
```

## Custom fields

Add static text fields with `custom_Label=value`:

```
custom_Pronouns=he/him
custom_Website=example.com
custom_Editor=neovim
```

These render like built-in fields (`Pronouns: he/him`) with the configured label color. You can place them anywhere in the field list and mix them with separators. No command execution — values are static strings only.

Text preserves UTF-8 and ANSI SGR colors, but discards malformed UTF-8 and
terminal control characters such as clipboard-setting escapes.

## Appearance

```
show_title=0
```

Hide the `user@host` title and its underline. Default is `1` (shown).
Also accepts `yes`/`no`/`true`/`false`.

```
label_color=magenta
```

Color of the labels (the "CPU:", "Memory:", etc. text). Accepts: `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white`, or an ANSI color number.

Numeric colors may contain digits and semicolons (for example `38;5;123`).
Invalid or oversized color values are ignored with a warning.

```
separator=-
```

Character used for the title separator line. Default is `-`.

```
box=1
```

Draw a Unicode box around the system info. `0` = off (default), `1` = on. Also accepts `yes`/`no`/`true`/`false`.

Additional settings are independent of the `box` toggle:

```ini
title=LoremIpsum
group_separator=─
custom_colon=0
box_thickness=thick
box_edges=sharp
box_style=dashed
```

`title` overrides the user@host heading, retaining the existing title separator.
`group_separator` replaces `---` gaps with repeated copies of one printable UTF-8 character, sized to the widest information line. Empty disables it.
`custom_colon=0` removes the colon from custom field labels while leaving built-in labels unchanged.

Custom fields can be assigned CSS-style IDs with `#id`, and individual settings override the global value regardless of where they appear in the file:

```ini
custom_colon=0
custom_Project#project=feh3D
custom_Developer#author=1devhq
custom_colon#project=1
```

This prints `Project: feh3D` and `Developer 1devhq`. The original label-specific form `custom_colon_Project=1` also works; an ID override takes precedence when both exist.

Group dividers can also be named and styled independently:

```ini
group_separator=─
os
kernel
---#hardware
cpu
gpu
---#footer
custom_Project#project=feh3D
group_separator#hardware=·
```

The hardware divider uses `·` while the footer inherits `─`. An empty `group_separator#id=` leaves that divider blank. Built-in fields can also carry IDs such as `kernel#system`; those IDs are reserved for future field-specific settings. IDs are internal and never appear in the rendered labels.

For an animated header that stays visible while typing in Bash, Zsh, or Fish, use:

```ini
persistent_shell=1
shell_type=bash
shell_lines=8
```

Launch `feh3D` without arguments to open the persistent layout, or explicitly run `feh3D-shell [bash|zsh|fish]`. This requires **tmux**. The animation runs in the top pane and your interactive shell occupies the bottom pane. It works in a bare Linux TTY as well as graphical terminals. Set `persistent_shell=0` or use a normal `feh3D --frames N` invocation for the original one-shot behavior. `shell_lines` controls the bottom pane (6 to 60 lines) and requires enough total terminal height for both panes. The launcher must be installed with `make install` or run with `sh ./feh3D-shell` from the repository.

`box_thickness` accepts `thin` (default) or `thick`.
`box_edges` accepts `rounded` (default) or `sharp`.
`box_style` accepts `solid` (default), `double`, `dashed`, or `dotted`.
Double borders use dedicated double-line glyphs regardless of thickness and edge selections. Unicode does not have heavy rounded corners, so thick rounded borders fall back to sharp corners.

The main config and custom logo live in `~/.config/feh3D/`. Existing `~/.config/fetch/` files are read as a fallback when their feh3D counterparts do not exist.

```
shading=.,-~:;=!*#$@
```

Custom shading ramp for the 3D rendering. Characters go from dimmest to brightest. Supports UTF-8. This implies ASCII shading mode.

```
shading_mode=ascii
```

Shading mode. `ascii` (default) uses the character ramp. `blocks` uses 2x2 quadrant blocks. `sextants` uses 2x3 sub-cell blocks for the sharpest edges (needs kitty, ghostty, foot, or wezterm). See [shading-modes.md](shading-modes.md).

## Logo colors

For logos without their own ANSI colors (custom logos, some distros), you can set two-tone coloring:

```
logo_outer=magenta
logo_inner=white
```

`logo_outer` is the extruded side color, `logo_inner` is the front/back face color. Accepts the same color names as `label_color`, or an ANSI number.

## 3D settings

```
light=top-left
```

Light direction. Options: `top-left` (default), `top-right`, `top`, `left`, `right`, `front`, `bottom-left`, `bottom-right`.

```
spin=xy
```

Which axes to rotate around. `x`, `y`, `z`, `xy`, `xz`, `yz` or `xyz` (default: `xy`).

```
speed=1.0
```

Rotation speed multiplier. Higher = faster.

```
size=1.0
```

Logo scale. `2.0` for double size, `0.5` for half. Range: 0.5 to 5.0.

```
depth=1.0
```

3D extrusion depth. Higher = chunkier relief. Range: 0.1 to 10.0. If not set, fetch auto-scales depth based on the logo's character variance so flat logos don't look paper-thin.

```
solid_edges=1
```

Give outline characters extruded side walls. Off by default, so the outline of relief logos stays clean while spinning. Turn it on for flat, solid logos (every character the same weight) so the rim isn't see-through edge-on.

```
height=36
```

Override the render height in rows. Default is auto (matches the number of info lines).

## Extra disks

Show additional mount points beyond the root filesystem:

```
disk=/home
disk=/data
```

Up to 8 extra mount points. Each one adds a line to the info output.

## Notes

- Lines starting with `#` are comments
- You don't need to remove the hint text in parentheses after values (e.g. `label_color=white (red, green, ...)`). The parser strips those automatically, except for `shading=`, `separator=`, and `disk=` which accept freeform strings
- CLI flags override config file settings
- If no config file exists, everything uses defaults
