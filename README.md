# feh3D

A fork of [areofyl/fetch](https://github.com/areofyl/fetch) that spins your distro logo in 3D with live-updating system info.

![demo](demo.gif)

Takes any ASCII/Unicode distro logo, turns each character into a point cloud
based on its visual density, and renders it as a rotating 3D relief with
Blinn-Phong shading. System info comes from system files, OS APIs, and
system utilities. Works on Linux and macOS.

Based on [gentoo.c](https://github.com/areofyl/gentoo.c).

## Build & run

```
make
./feh3D
```

Press any key to stop. The keypress passes through to the shell, so it
works as a startup fetch. Ctrl-C works too (but is less cool). Click and
drag the logo to rotate it by hand, release to fling it spinning.

## Image formats and experimental video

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

## Three distinct logo modes

feh3D now has three separate logo renderers. **ASCII mode** keeps the original ASCII, blocks and sextants shading. **Image mode** maps the *actual PNG* (a distro icon or user-supplied picture) onto the front and back of a rotating rectangular 3D slab, with **uniform adjustable thickness across the entire image**. **Extrude mode** uses the image's alpha silhouette to construct a thicker cut-out shape with side walls along its opaque edges.

```sh
# Original terminal character rendering, with the existing shading modes
feh3d --logo-mode ascii --shading-mode ascii
feh3d --logo-mode ascii --shading-mode blocks
feh3d --logo-mode ascii --shading-mode sextants

# Actual image textured onto a rotating rectangular slab
feh3d --logo-mode image --logo-file ~/Pictures/arch.png \
  --logo-thickness 0.5 --graphics kitty

# Cut-out alpha silhouette with side walls, NOT a rectangle
feh3d --logo-mode extrude --logo-file ~/Pictures/arch.png \
  --logo-thickness 1.2 --graphics iterm2
```

The equivalent `~/.config/feh3D/config` settings are:

```ini
logo_mode=image
logo_file=~/Pictures/arch.png
logo_thickness=0.5
graphics=auto
```

Thickness is adjustable for **both** `image` and `extrude` (`0.01` to `3.0`; `--image-thickness` is also accepted). In image mode it thickens the rectangular slab without changing its outline; in extrude mode the solid follows the visible alpha shape. Transparent areas remain transparent on the faces. Native decoding supports **8-bit non-interlaced PNG**, while additional image formats can be decoded through installed ImageMagick or FFmpeg codecs. Linux searches common installed distro PNG icon paths if `logo_file` is omitted, but distro icon discovery is best-effort, and supplying an image file is the reliable option on both macOS and Linux.

`graphics=auto` recognizes compatible Kitty, Ghostty, WezTerm, and iTerm2 terminals and otherwise falls back to text display; `--graphics kitty` and `--graphics iterm2` explicitly force the corresponding inline-image protocol. `--renderer cpu` is the implemented image renderer. **GPU and hybrid backends are not implemented** and report an error instead of faking acceleration. PNG frames are encoded with zlib, and the terminal displays them; the 3D rasterization itself runs on the CPU.

This is genuine rotation of the PNG texture/alpha silhouette, not a PNG screenshot of the ASCII logo.

### Image-mode appearance and animation troubleshooting

Image mode now **samples textures along the sides** of the thick slab; it no longer stretches a single corner pixel across an entire edge. The PNG's original color still affects the slab's edge texture. Use a smaller `logo_thickness` for a subtler 3D edge.

The image's display rectangle uses terminal **pixel-cell proportions**, rather than assuming a terminal row and column occupy square pixels. iTerm2 uses `preserveAspectRatio=1`, and image-mode updates avoid clearing the left-hand image cells on every frame. These reduce visual stretching and the image disappearing between frames. For smoothest animations on compatible newer iTerm2 versions, `--graphics kitty` is another option. Terminal compatibility and smoothness vary.

 See the [Kitty graphics protocol](https://sw.kovidgoyal.net/kitty/graphics-protocol/) and [iTerm2 image documentation](https://iterm2.com/documentation-images.html) for terminal compatibility.

## Install

On Linux, `make install` installs to `/usr/bin` by default and provides **both** commands, `feh3D` and `feh3d`:

```sh
make
sudo make install
feh3D --version
feh3d --help
```

Override the prefix when needed, for example `make install PREFIX="$HOME/.local"` (ensure `~/.local/bin` is in your `PATH`). On **macOS**, System Integrity Protection protects `/usr/bin`, so use `sudo make install PREFIX=/usr/local` instead. Both command spellings point to the same executable.

### Upgrading an older feh3D installation

From an up-to-date checkout of this repository, run:

```sh
git pull --ff-only
make
sudo make upgrade
feh3d --version
```

`make upgrade` installs the rebuilt version over the existing one using an atomic file replacement, preserving your configuration in `~/.config/feh3D/`. On Linux with the default `PREFIX=/usr`, it also migrates a verified older `/usr/local/bin/feh3D` installation to `/usr/bin/feh3D` and removes its old lowercase symlink if present. Unrecognized binaries are **not** deleted. It does **not** download new source code: update your checkout first. For macOS, run `sudo make upgrade PREFIX=/usr/local`; to upgrade a custom installation, use the same `PREFIX` as your initial installation. `DESTDIR` is supported for staged packaging/tests.

<details>
<summary><h2>Upstream fetch packages (not feh3D)</h2></summary>

### Arch Linux (AUR)
Maintainer: [@PlayRood32](https://github.com/PlayRood32)

You can install `fetch-git` from the AUR using your favorite AUR helper:

```bash
yay -S fetch-git
```
or
```bash
paru -S fetch-git
```

*The `fetch-git` AUR package was not compromised in the AUR package hack. It is maintained and up to date.*

### Nix
Maintainer: [@Ghastrum](https://github.com/Ghastrum)

Fetch is available in **[nixpkgs unstable](https://search.nixos.org/packages?channel=unstable&query=fetch#show=fetch)**, or as a [flake](https://github.com/areofyl/fetch/tree/main/nix).

**Try out fetch!**
```
nix-shell -p fetch
```

Add to your ```configuration.nix``` or ```home.nix```.

```nix
environment.systemPackages = [
  ...
  pkgs.fetch
  ...
];
```

### Homebrew (macOS)
Maintainer: [@areofyl](https://github.com/areofyl)

```bash
brew tap areofyl/fetch
brew install fetch-git
```

### Fedora Linux
Maintainer: [@RealOrangeKun](https://github.com/RealOrangeKun)

You can install `fetch` from COPR:

```bash
sudo dnf copr enable realorangekun/fetch
sudo dnf install fetch
```

Or build an RPM package locally:

```bash
sudo dnf install @development-tools
rpmbuild -ba fetch.spec
sudo dnf install ~/rpmbuild/RPMS/*/fetch-*.rpm
```

### openSUSE
Maintainer: [@RealOrangeKun](https://github.com/RealOrangeKun)

You can install `fetch` from the Open Build Service:

```bash
sudo zypper addrepo https://download.opensuse.org/repositories/home:RealOrangeKun/openSUSE_Tumbleweed/home:RealOrangeKun.repo
sudo zypper refresh
sudo zypper install fetch
```

Or build an RPM package locally:

```bash
sudo zypper install -t pattern devel_basis
rpmbuild -ba fetch.spec
sudo zypper install ~/rpmbuild/RPMS/*/fetch-*.rpm
```

### Ubuntu / Debian
Maintainer: [@RealOrangeKun](https://github.com/RealOrangeKun)

You can install `fetch` from the PPA:

```bash
sudo add-apt-repository ppa:realorangekun/fetch
sudo apt update
sudo apt install fetch
```

Or build a `.deb` package locally:

```bash
sudo apt install build-essential devscripts debhelper
dpkg-buildpackage -us -uc -b
sudo apt install ../feh3D_*.deb
```

Or install it with `pacstall`:
```
pacstall -I fetch-git
```

### Gentoo Linux (GURU)
Maintainer: [@Leb02](https://github.com/Leb02)

You can install `fetch` from the GURU repository using:

```bash
eselect repository enable guru
emaint sync -r guru
emerge -a app-misc/fetch
```

As for all GURU packages, you will have to add the package in your `package.accept\_keywords` directory if `~arch` is not already set.

</details>

## Logos

Custom logos: [docs/custom-logos.md](docs/custom-logos.md)

By default it auto-detects your distro and grabs the logo from fastfetch
(if installed) with its original per-character colors preserved. Works with
any of fastfetch's 500+ distro logos!

You can also specify one directly:

```
./feh3D -l arch
./feh3D -l NixOS
./feh3D -l asahi
```

Or drop a custom logo in `~/.config/feh3D/logo.txt`:

```
# distro: gentoo
         -/oyddmdhs+:.
     -odNMMMMMMMMNNmhy+-`
...
```

Without fastfetch, the built-in Gentoo logo is used.

## System info

System info is gathered from system files and OS APIs, with utilities such as
`lspci` and `system_profiler` used for some fields. Fastfetch and neofetch are
not required:

- **OS** - `/etc/os-release`
- **Host** - `/proc/device-tree/model` or `/sys/class/dmi/id/product_name`
- **Kernel** - `uname()`
- **Uptime** - `/proc/uptime`
- **Packages** - emerge, pacman, dpkg, rpm, xbps, apk, flatpak, brew, nixpkgs
- **Shell** - parent process detection (not just `$SHELL`)
- **Display** - per-connector DRM enumeration (multi-monitor): active resolution and refresh rate from the CRTC mode, monitor name and physical size from EDID, built-in vs external
- **WM** - process scanning + DE-to-WM mapping
- **Display Manager** - process scanning
- **Theme/Icons/Font** - `~/.config/gtk-3.0/settings.ini`, `~/.gtkrc-2.0`, and Qt (`qt6ct`/`qt5ct`, `~/.config/kdeglobals`) on Linux, `defaults read` (macOS)
- **Cursor** - `~/.config/gtk-3.0/settings.ini` (Linux only)
- **CPU** - `/proc/cpuinfo`, device-tree (Apple Silicon), or `sysctl` (macOS)
- **GPU** - DRM + `lspci` for full names (Linux), `system_profiler` (macOS)
- **Memory/Swap** - `/proc/meminfo` (Linux), `vm_stat` (macOS)
- **Disk** - `statvfs()` + `/proc/mounts` (Linux), `getmntinfo` (macOS) – supports multiple mount points via config
- **Battery** - `energy_now/energy_full` plus `model_name` (Linux), IOKit (macOS)
- **Power Profile** - `/sys/firmware/acpi/platform_profile`, fallback `powerprofilesctl get 2>/dev/null` (Linux)
- **Local IP** - `getifaddrs()`

Stats like memory, battery, and uptime update in real-time while the logo spins.

## Config

feh3D uses `~/.config/feh3D/config` (falling back to existing upstream fetch settings in `~/.config/fetch/`). The configuration is a plain text file: list information fields on their own lines and use `key=value` for settings. These are **config options**, not shell commands.

Full reference: [docs/configuration.md](docs/configuration.md)

### Example configuration

Create `~/.config/feh3D/config` with a working layout that demonstrates the newer customization options:

```ini
# Information fields, in display order
os
host
kernel
uptime
---
cpu
gpu
memory
swap
---
packages
shell
terminal
display
wm
displaymanager
theme
icons
font
cursor
disk
ip
battery
powerprofile
locale
colors

# Custom static fields
custom_Project=feh3D
custom_Website=github.com/1devhq/feh3D

# Header and separators
title=siLinux
show_title=1
separator=─
group_separator=─
custom_colon=0

# Border appearance
box=1
box_thickness=thick
box_edges=sharp
box_style=dashed

# Colors and 3D rendering
label_color=magenta
logo_outer=magenta
logo_inner=white
shading_mode=ascii
spin=xy
speed=1.0
size=1.0
depth=1.0
v_alignment=top
h_alignment=left
```

### Multiple IDs on one entry

A field, separator, or standalone text entry can have **multiple alias IDs** separated by commas. Every existing ID-based feature, including colors, boxes, colon overrides and named group separators, can use **any** alias:

```ini
os#system,primary
text#heading,banner=SYSTEM OVERVIEW
custom_Status#state,health=Running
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
```

Use an exact ID token, not part of a token. Single-ID entries still work unchanged. When multiple matching overrides for a property exist, the last applicable one in the config takes precedence.

### ID-based customization

The main branch now supports **ID-aware configuration** for built-in fields, custom fields and named separators. All examples below work in the standard build:

```ini
os#os-primary
cpu#cpu-main
---#hardware
gpu#gpu-main
custom_Status#status=Ready
custom_colon#status=0
custom_colon_Status=1
group_separator=─
group_separator#hardware=═
```

- `field#id` assigns an identifier to a built-in field.
- `---#id` assigns an identifier to a group separator, and `group_separator#id=<character>` overrides it.
- `custom_Label#id=value` gives a custom field an ID.
- `custom_colon#id=0|1` toggles the colon on a custom field by ID, while `custom_colon_Label=0|1` targets its visible label.

### Standalone custom text

Use `text=...` for a literal line of text with **no label, colon, or automatic value**. Unlike `custom_Label=value`, everything after the first `=` is rendered as the content:

```ini
text=Welcome to feh3D!
text#banner=SYSTEM OVERVIEW
---#hardware
cpu
memory
text#footer=Rendered using feh3D

# Named text supports the same ID-based box controls
box#banner=1
box_style#banner=double
box#footer=1
box_style#footer=dotted
box_spacing=1
```

Standalone text stays in the same field order as the other config entries, supports UTF-8, and is sanitized to remove unsafe terminal control sequences. Up to 16 standalone text entries are supported. `text#id=...` assigns an optional ID for per-entry boxing; plain `text=...` requires no ID.

**Text colors:** `text_color=<color>` sets the default color for standalone text, while `text_color#id=<color>` overrides an individual text entry. Text stays unlabeled, and the *same ID* can be used with boxing and other compatible customization features:

```ini
text=Ordinary announcement
text#notice=Important announcement
text#footer=Made with feh3D
text_color=cyan
text_color#notice=red
text_color#footer=38;5;123
box#notice=1
box_style#notice=double
```

Leave `text_color` unset for the original terminal-colored text behavior. IDs are reusable: text color, boxing, styles, and future compatible settings should target the same `#id`. Colors accept the same validated names and numeric ANSI SGR codes as label colors.

### Per-label colors

Set a default color or override a specific label or ID. ID-based settings take precedence over label-name settings:

```ini
os#system
cpu#processor
custom_Status#status=Ready

label_color=magenta
label_color_OS=green
label_color#system=red
label_color#processor=cyan
label_color_Status=white
label_color#status=blue
```

Color names are `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, and `white`. Validated numeric ANSI SGR codes are supported too, for example `38;5;123`.

### Boxes for individual fields and named groups

Box selected fields by label or ID, or box a named group following `---#id`. Each box can have its own border style:

```ini
os#primary
custom_Status#status=Running
custom_Next#next=Ready
---#hardware
cpu
gpu

box#primary=1
box_style#primary=double
box_Status=1
box_style#status=dotted
box#next=1
box_style#next=dashed
box_group#hardware=1
box_style_group#hardware=double
box_thickness_group#hardware=thick
box_edges_group#hardware=sharp

# Between 0 and 4 blank lines between consecutive boxes
box_spacing=2
```

Use `box_Label=1`, `box#id=1`, or `box_group#id=1` to enable a selected box. Per-box `box_style`, `box_thickness`, and `box_edges` settings accept the same label/ID suffixes, including `_group#id`. A named group box takes precedence over individual boxes inside it. The existing `box=1` remains the whole-info outer box and `box_spacing` defaults to `0`.

Only the ID-related configuration features were ported; `persistent_shell=1` remains exclusive to the experimental branch. See [the configuration reference](docs/configuration.md#id-based-settings) for details.

Use `---` to insert a group break. With `group_separator=─`, the breaks become visible separator lines. `custom_colon=0` removes colons from custom labels, not built-in labels. The box options are independent: `box_thickness` (`thin`/`thick`), `box_edges` (`rounded`/`sharp`), and `box_style` (`solid`/`double`/`dashed`/`dotted`). Remove any field or option you do not want.

## Options

| Flag | Description |
|------|-------------|
| `-l`, `--logo <name>` | Use a logo from fastfetch by name |
| `--rotate-x` | Lock rotation to X axis only |
| `--rotate-y` | Lock rotation to Y axis only |
| `--rotate-z` | Lock rotation to Z axis only |
| `-s`, `--speed <float>` | Speed multiplier (default 1.0) |
| `--size <float>` | Scale the logo (e.g. 2.0 for double size) |
| `--depth <float>` | Scale the 3D depth (default 1.0) |
| `--height <n>` | Override render height in rows |
| `--box` | Draw a border box around the info block |
| `--no-info` | Just the logo, no system info |
| `--no-color` | Disable coloring |
| `--frames <n>` | Stop after n frames |
| `--duration <seconds>` | Stop after the allotted rendering time (0.001–86400 seconds) |
| `--benchmark` | Measure rendering speed without terminal output or frame delays |
| `--shading-mode <mode>` | `ascii` (default), or opt into sub-cell blocks with `sextants` (2x3) or `blocks` (2x2) |
| `--shading-chars <str>` | Custom shading ramp, supports UTF-8 |
| `-h`, `--help` | Show help (works with both `feh3D` and `feh3d`) |
| `-V`, `--version` | Show version |

CLI flags override config file settings.

Use `./feh3D --duration 5` to animate for approximately five seconds. Timing
starts after startup and system-info collection. If both `--frames` and
`--duration` are supplied, the first limit reached stops the run. The current
frame finishes before stopping, so a slow frame or terminal write can overrun
the duration.

## Benchmark

```
./feh3D --benchmark --frames 10000
./feh3D --benchmark --duration 10
```

Reports elapsed time, FPS, milliseconds per frame, and a checksum of the final
frame. The timed loop includes rotation, projection, shading, and frame-buffer
construction. Startup, system info, terminal output, and the normal frame delay
are excluded.

For repeatable runs, benchmark mode ignores your config and custom logo file,
uses the built-in Gentoo logo, and assumes a 120-column, 40-row terminal.
Rendering flags such as `--size`, `--rotate-z`, and `--shading-mode` still work;
`--logo` explicitly selects a fastfetch logo. The report includes the resulting
canvas dimensions and point count. Input and terminal resizing are ignored.

The default is 1000 frames when no duration is supplied. With `--duration`,
there is no frame limit unless you also set a positive `--frames` value.
Benchmark mode requires a positive frame count or a duration.
Duration uses a monotonic clock and is checked before each frame; this adds
timing overhead compared with a frame-count-only benchmark.
Compare runs with the same build settings and rendering options. The final-frame
checksum helps spot output changes, but is not a check of every rendered frame.

## Shading modes

Full reference: [docs/shading-modes.md](docs/shading-modes.md)

ASCII is the default. The sub-cell modes are opt-in, and trade the donut.c look
for a silhouette that lands on a fraction of a cell instead of snapping to the
character grid.

| `ascii` (default) | `blocks` | `sextants` |
|:---:|:---:|:---:|
| ![ascii](docs/shading-ascii.png) | ![blocks](docs/shading-blocks.png) | ![sextants](docs/shading-sextants.png) |
| brightness mapped onto `.,-~:;=!*#$@`, one character per cell | coverage sampled 2×2, edges on quadrants | coverage sampled 2×3, edges on block sextants |

`sextants` needs a terminal that draws the Symbols for Legacy Computing block
(kitty, Ghostty, foot and WezTerm do it themselves, so the font does not matter);
`blocks` works anywhere with a UTF-8 locale.

Same logo, same frame, same terminal palette in all three.

## Contributing

PRs are welcome! If you want to add a feature, fix a bug, or package fetch for
your distro, go for it. I try to keep the codebase small and easy to understand,
so smaller PRs are easier to merge than big ones.

If you want to chat about ideas before writing code, reach out on
[Reddit](https://www.reddit.com/user/areofyl) or open an issue.

## How it works

For a deep dive with visuals and code, see the [full blog post](https://asdesai.com/blog/how-fetch-works/).

1. **Logo loading** – reads ASCII/Unicode art from `~/.config/feh3D/logo.txt` or
   grabs a distro logo via fastfetch. ANSI color codes are parsed and preserved
   per-character.

2. **Heightmap** – each character gets a weight based on visual density (`@` is
   heavy, `.` is light, `█` is full, `░` is thin). The weight becomes a Z height,
   turning the flat logo into a 3D relief map. Logos with low height variance
   (uniform characters) get their depth auto-scaled so they don't look flat.

3. **Point cloud** – the heightmap is sampled into 3D points. Interior cells get
   multiple Z layers for a solid extrusion, edge cells get only front and back
   faces by default to keep outlines clean. Set `solid_edges=1` to add side
   walls to outline cells on flat, solid logos.

4. **Surface normals** – computed from the height gradient at each cell using
   finite differences, giving each point a direction for lighting.

5. **Rotation + projection** – every frame, points and surface normals are
   rotated around the selected X, Y, and/or Z axes (X/Y by default). Points
   are then perspective-projected onto the terminal grid with a z-buffer to
   handle occlusion.

6. **Shading** – Blinn-Phong lighting (diffuse + specular) gives every visible
   point a brightness, which maps onto the `.,-~:;=!*#$@` ramp, one character
   per cell. `--shading-mode sextants` or `blocks` instead samples coverage
   finer than the character cell – 2×3 or 2×2 – and each cell picks whichever
   glyph carries the right amount of ink: a shade block (`░▒▓█`) where the cell
   is filled, a partial block where the silhouette cuts through it. So an edge
   lands on a fraction of a cell instead of snapping to the character grid.

   Logos that ship their own colors keep them. The rest are two-toned by
   surface: front and back faces in `logo_inner`, extruded sides in
   `logo_outer`.

7. **Rendering** – the entire frame is written in a single `write()` syscall to
   avoid flicker. System info is displayed alongside the animation and
   fast-changing fields (uptime, memory, swap, battery) update live roughly
   every second.

Single-file C, linked with libm and, on macOS, the system IOKit and
CoreFoundation frameworks. Fastfetch is optional for loading distro logos.
