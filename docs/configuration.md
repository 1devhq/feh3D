# Configuration

feh3D (also runnable as `feh3d` after installation) is configured through `~/.config/feh3D/config`. If the file doesn't exist, all fields are shown in the default order.

## Quick example (including newer options)

Create `~/.config/feh3D/config` using the following text. Keys such as `title`, `group_separator`, `custom_colon`, `box_thickness`, `box_edges`, and `box_style` are settings in this file, not terminal commands.

```ini
os
host
kernel
uptime
---
cpu
gpu
memory
---
packages
shell
displaymanager
powerprofile
custom_Project=feh3D

title=siLinux
show_title=1
separator=─
group_separator=─
custom_colon=0
box=1
box_thickness=thick
box_edges=sharp
box_style=dashed
v_alignment=top
h_alignment=left
```

For upgrades, update your source checkout (`git pull --ff-only`) and run `make && sudo make upgrade`. On Linux the default upgrade replaces the installed binary under `/usr/bin` and migrates verified older feh3D installs from `/usr/local/bin`. Your home-directory config is preserved. For macOS, use `sudo make upgrade PREFIX=/usr/local`. The upgrade target does not fetch new sources or delete unrecognized applications.

To run it after installing, use either `feh3D` or `feh3d`. The install prefix defaults to `/usr` on Linux (`/usr/bin`); macOS users should choose `PREFIX=/usr/local` because `/usr/bin` is system-protected.

## Additional image formats and experimental video

**Still images:** PNG decodes natively. JPEG/JPG, SVG, WebP, JPEG XL (`.jxl`), GIF, AVIF, TIFF, HEIC and other formats can be used **when ImageMagick or FFmpeg is installed with support for that codec**. Detection is based on the file contents and decoder, not merely the filename. Format support depends on the local decoder build: JPEG XL is not guaranteed. Animated-image formats currently load their first frame unless used through video mode. For SVG, rendering a still image requires an SVG-capable delegate.

```sh
feh3d --logo-mode image --logo-file ~/Pictures/logo.webp --graphics iterm2
feh3d --logo-mode extrude --logo-file ~/Pictures/logo.svg --graphics kitty
feh3d --logo-mode image --logo-file ~/Pictures/logo.jxl --graphics kitty
```

**Experimental video:** Run a local video as a rotating textured slab or alpha-extruded shape. FFmpeg streams bounded 128×128 RGBA frames at 1–15 FPS; video loops, audio is disabled, and 3D rotation runs while the texture changes. MP4, WebM, MOV, MKV, APNG and animated formats work when your FFmpeg decoder can open them. It is experimental, CPU-rendered, and may be slow or flicker depending on the terminal.

```ini
logo_mode=video
video_file=~/Videos/logo.webm
video_fps=10
video_shape=image
logo_thickness=0.4
graphics=auto
```

```sh
feh3d --logo-mode video --video-file ~/Videos/logo.mp4 --video-fps 10 --video-shape extrude --graphics iterm2
```

**Security and limits:** Only existing local regular files are accepted. External decoders are launched with explicit argument arrays, not through a shell. Installed third-party decoders process the media, so use trusted files and keep them updated. Native PNG input has a 1024×1024 pixel / 16 MiB file limit; video frames are capped at 128×128 and 15 FPS. GPU and hybrid raster backends are still unsupported.

## Logo modes and actual image rendering

`logo_mode=ascii` (default) keeps the existing **ASCII / blocks / sextants** terminal character renderer. This is separate from the image transport selected with `graphics=`.

`logo_mode=image` loads a **real PNG logo or picture** and renders it as a rotating, textured **rectangular slab with uniform thickness**. `logo_mode=extrude` instead extrudes the **visible alpha silhouette** into a solid with side walls at its edges. Neither mode creates a PNG from the ASCII logo.

```ini
# Choose precisely one
logo_mode=image
# logo_mode=extrude
# logo_mode=ascii

logo_file=~/Pictures/custom-logo.png
logo_thickness=0.6
graphics=auto
```

`logo_thickness` accepts `0.01` through `3.0` in **both** image and extrude modes. `image_thickness` is a compatibility alias for the same setting. Image mode applies this thickness to the whole rectangular slab; extrude uses the picture's transparency to determine its shaped outer walls.

```sh
feh3d --logo-mode ascii --shading-mode sextants
feh3d --logo-mode image --logo-file ~/Pictures/logo.png --logo-thickness 0.5
feh3d --logo-mode extrude --logo-file ~/Pictures/logo.png --logo-thickness 1.0
feh3d --logo-mode image --logo-file ~/Pictures/logo.png --graphics iterm2
```

The CPU software renderer projects and lights the textured slab or cut-out solid, encodes the rendered pixels as PNG, and sends each frame to the terminal. `graphics=auto` (default) uses Kitty graphics for recognized Kitty/Ghostty/WezTerm sessions, iTerm2 inline PNG for iTerm2, and ASCII on unknown/noninteractive terminals. You can force `graphics=kitty`, `graphics=iterm2`, or `graphics=ascii`; forcing an unsupported protocol may display escape sequences instead of the image.

**Supported input:** 8-bit, non-interlaced PNG with transparency, RGB, grayscale or palette images. Maximum image size is 1024 × 1024 pixels; the source file is capped at 16 MiB. Other formats are automatically converted through an available ImageMagick or FFmpeg decoder; format availability depends on installed codecs. If no image path is set, Linux tries several common distro-logo PNG paths; success depends on installed icon packages. On macOS, specify `logo_file`.

`--renderer cpu` is the implemented backend. **GPU and hybrid rendering are not implemented**; both flags fail explicitly. Rendering an actual image does not mean GPU-accelerated rendering. The image path does not invoke shell commands, and the older text renderer remains available for terminals lacking inline image support.

### Troubleshooting image flicker, stretched logos, and colored slab sides

- Image-mode slabs now texture their sides from the corresponding PNG edge pixels instead of one color taken from a corner. If your source has bright edge pixels, the 3D side walls will reflect those colors. Reduce `logo_thickness` to make the sides smaller.
- The PNG renderer now uses the terminal's physical pixel-to-cell dimensions (with a sane fallback), and iTerm2 preserves aspect ratio rather than stretching image pixels across square-sized cells.
- Per-frame UI updates avoid clearing the logo area, which previously made animations flicker or disappear. Newer iTerm2 versions may also support Kitty graphics; trying `--graphics kitty` can improve replacement behavior.
- Transparent PNGs work best for silhouette-based `logo_mode=extrude`. For a uniform rectangular slab regardless of transparency, use `logo_mode=image`.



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
displaymanager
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
powerprofile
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

## Standalone text (without labels)

Use `text=...` to insert literal text among system-info fields. It is displayed **without a label, colon, or generated value**. This is separate from `custom_Label=value`, which creates a labeled field.

```ini
show_title=0
text=Welcome!
os
---#hardware
text#heading=HARDWARE
cpu
gpu
text#note=This is ordinary text; = signs are kept.

box#heading=1
box_style#heading=double
box#note=1
box_style#note=dotted
box_spacing=1
```

`text#id=content` attaches an optional ID to the line. This makes it usable with `box#id`, `box_style#id`, `box_thickness#id`, and `box_edges#id`. The line still renders only its content, not the ID. Without an ID, `text=content` displays normally. Up to **16** text entries are allowed; they follow the order they appear in the config. UTF-8 is supported and potentially unsafe terminal control sequences are sanitized. Text is static, not evaluated as a shell command, and is not a dynamic system-info field.

### Text color and reusable IDs

By default, standalone text uses the terminal's normal text color. You can set a default or override it for a named line:

```ini
text#heading=SYSTEM OVERVIEW
text#notice=This is important
text=No ID required here

text_color=white
text_color#heading=cyan
text_color#notice=38;5;203

# Reuse the same heading ID for a styled border
box#heading=1
box_style#heading=double
```

`text_color=<color>` applies to all standalone text. `text_color#id=<color>` wins for the matching named entry. Supported colors match `label_color`: `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white`, or a validated ANSI SGR sequence such as `38;5;123`. Invalid colors are rejected without replacing a valid earlier setting. Text color changes only the text, not its box borders, other labels, or values.

**Compatibility convention:** Define an entry's ID once with `text#id=...` and reuse that exact ID with `text_color#id`, `box#id`, `box_style#id`, `box_thickness#id` and `box_edges#id`. Existing label color IDs are independent, but use the same selection precedence: explicit ID overrides are more specific than label-name overrides. This convention should be followed by future compatible customization features.

## Multiple ID aliases

Use comma-separated IDs to give one field or layout element multiple names. **All ID-aware customization commands accept any alias**:

```ini
os#system,primary
text#heading,banner=SYSTEM OVERVIEW
custom_Status#status,health=Online
---#hardware,components
cpu#processor,compute
gpu

label_color#primary=red
text_color#banner=cyan
custom_colon#health=0
box#heading=1
box_style#banner=double
box_group#components=1
box_style_group#hardware=dashed
group_separator#hardware=═
```

Each token is matched exactly, so `heading` does not accidentally match `heading-extra`. An entry can still have just one ID. The ID list is limited to 63 bytes per entry; when several aliases select the same setting, the last matching override wins. Labels, groups, and text use the same ID matching rules for colors, borders, styles, and other compatible options.

## ID-based settings

**Availability:** The ID syntax is supported on `main`. It was selectively ported from `feat/persistent-shell`; the actual persistent-shell feature remains experimental.

IDs let you target a particular field or separator without relying on its visible label.

```ini
os#primary-os
cpu#main-cpu
---#hardware
gpu#main-gpu
custom_Project#project-name=feh3D
custom_Status#status=Running
---#extras
custom_Website=github.com/1devhq/feh3D

# Global defaults
group_separator=─
custom_colon=1

# Per-ID and per-label overrides
group_separator#hardware=═
group_separator#extras=·
custom_colon#project-name=0
custom_colon_Status=0
```

In this syntax, `os#primary-os` assigns the ID `primary-os` to the built-in OS field. `---#hardware` creates a named group break. Its character can be changed independently by `group_separator#hardware=═`. A blank `group_separator#id=` disables the drawn line for that particular break.

`custom_Project#project-name=feh3D` gives the custom field **Project** an ID of `project-name`. `custom_colon#project-name=0` disables the colon using that ID; `custom_colon_Project=0` would target the field by its visible label instead. Per-field overrides take precedence over the global `custom_colon` setting; when both a matching label and matching ID override exist, the ID override is applied last.

All examples in this section work in the normal `main` build. ID settings control presentation only and do not invoke a shell.

## Label colors per field or ID

The global `label_color` is the fallback. Override an individual built-in or custom label using the visible name (`label_color_CPU`) or the field identifier (`label_color#processor`). The ID selector wins when both match.

```ini
cpu#processor
os#system
custom_Status#status=Running

label_color=magenta
label_color_CPU=green
label_color#processor=cyan
label_color_OS=yellow
label_color#system=red
label_color_Status=white
label_color#status=blue
```

Supported color names: `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white`. Numeric ANSI SGR color sequences such as `38;5;123` are allowed after validation; invalid values are ignored. This changes label colors only, not values or the 3D logo.

## Scoped boxes and blank-line spacing

Besides the original `box=1` that wraps the entire information area, individual fields and named groups can have independent boxes. Use `field#id` to name a field, `---#id` to start a named group, and the following selectors:

| Selector | Purpose |
|---|---|
| `box_Label=1` | Box a field by its visible label (for example `CPU`, `Status`) |
| `box#id=1` | Box a built-in or custom field by its explicit ID |
| `box_group#id=1` | Box everything after the named `---#id` until the next separator |
| `box_style_Label=double` / `box_style#id=double` | Per-field line style |
| `box_style_group#id=double` | Per-group line style |
| `box_thickness_Label=thick` / `box_thickness#id=thick` | Per-field border thickness |
| `box_thickness_group#id=thick` | Per-group border thickness |
| `box_edges_Label=sharp` / `box_edges#id=sharp` | Per-field corner shape |
| `box_edges_group#id=sharp` | Per-group corner shape |
| `box_spacing=2` | Add 0–4 blank lines between adjacent boxes (default 0) |

```ini
show_title=0
os#main-os
custom_Status#status=Ready
custom_Next#next=Fine
---#hardware
cpu
gpu

box#main-os=1
box_style#main-os=double
box_Status=1
box_style#status=dotted
box#next=1
box_style#next=dashed
box_group#hardware=1
box_style_group#hardware=double
box_thickness_group#hardware=thick
box_spacing=2
```

Box styles support `solid` (default), `double`, `dashed`, and `dotted`; thickness is `thin` or `thick` and edges are `rounded` or `sharp`. A selected box is disabled by `box#id=0`, `box_Label=0`, or `box_group#id=0`. Field ID settings take precedence over label settings; changing the style alone does not enable a box. If a named group is boxed, its group box takes precedence over boxes for individual fields inside it. The old `box=1` works alongside these settings as an outer wrapper. When rendering is close to the internal line limit, selective box decorations may be omitted to retain the content.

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

## Layout alignment

```ini
v_alignment=top
h_alignment=left
```

`v_alignment` accepts `top` (default), `center`, or `bottom`; `h_alignment` accepts `left` (default), `center`, or `right`. They position the 3D logo within its rendering area.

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
