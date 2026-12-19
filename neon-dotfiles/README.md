# 電脳 neon-dotfiles

Sci-fi anime themes for **i3 on X11**: animated wallpaper, Japanese labels that glitch into English
on hover, glitching windows, and one matching look for GTK, Qt and KDE apps.
Switching is live, and your own setup stays available as the "classic" theme.

| 電脳 Neon | 白昼 Neon White |
|---|---|
| ![](docs/neon.jpg) | ![](docs/neon-white.jpg) |
| ![](docs/neon-apps.jpg) | ![](docs/neon-white-apps.jpg) |

**Theme menu** (`$mod+Shift+t`, or right-click the logo in the bar)

![](docs/menu.jpg)

## Install

```sh
git clone https://github.com/ThomasHochet/dotfiles.git ~/dotfiles
cd ~/dotfiles/neon-dotfiles
./install.sh
```

The script checks dependencies, links `neon/` to `~/.config/i3/neon` and `bin/rofi` to `~/.local/bin/rofi`,
and renders the wallpapers for your screen. Existing files are moved aside, not deleted.
It does not edit your i3 config. Do that part by hand:

1. Move your `bar { }` block, wallpaper command and `client.*` colours from `~/.config/i3/config`
   to `~/.config/i3/themes/classic.conf`. That becomes the "classic" theme.
2. Add to the end of `~/.config/i3/config`:

   ```
   bindsym $mod+Shift+t exec --no-startup-id ~/.config/i3/neon/theme menu
   include ~/.config/i3/theme.conf
   ```

`~/.local/bin` has to come before `/usr/bin` in `PATH`, so that the rofi wrapper is found first.

### Dependencies

- **Desktop:** i3, [eww](https://github.com/elkowar/eww), picom (the [pijulius fork](https://github.com/pijulius/picom),
  for its animations), mpv, feh, dunst, rofi, libnotify, ffmpeg, xrandr, libpulse, power-profiles-daemon
- **Python:** python-gobject, python-cairo, python-i3ipc, python-xlib, python-numpy, python-pillow
- **App themes:** GTK 3 and 4, glib2 tools (`gresource`), kvantum (+ kvantum-qt5), qt6ct with `QT_QPA_PLATFORMTHEME=qt6ct`
- **Fonts:** JetBrainsMono Nerd Font, Noto Sans CJK, Noto Serif CJK
- **Icons:** Tela-circle-dracula (Neon), Tela-circle-pink (Neon White)
- **Optional:** xembedsniproxy (old-style tray icons), a VA-API driver (much less CPU for the wallpaper)

### Made for my laptop, check these

In `neon/templates/eww/eww.yuck`: the battery is `BAT1`, the temperature sensor is `CORETEMP_PACKAGE_ID_0`,
the clock opens Morgen, and the power buttons call `~/.config/i3/scripts/powermenu` and `power-profiles`
(the EndeavourOS i3 scripts, not included here).

## Use

```
~/.config/i3/neon/theme menu | next | list | NAME | reload
~/.config/i3/neon/wallpaper add FILE... | next | prev | list | NAME | reset | remove NAME
~/.config/i3/neon/desktop/toggle dashboard | visualizer [on | off]
~/.config/i3/neon/outline on | off      # cut-corner outline around windows
```

### Calendar

Click the date in the bar. Scroll or use the arrows to change month, click the month to come back to today.
Weeks start on Monday (`FIRST` in `neon/bar/cal.py`).

### Desktop

An empty workspace shows a dashboard (clock, gauges, network, media controls, shortcuts) and an audio visualizer.
Both stop as soon as a window opens. The visualizer reads the monitor of your default output, never a microphone.
The dashboard is in `neon/templates/eww/`, the rest in `neon/desktop/`. The shortcuts open kitty, Firefox and Thunar.

### Wallpapers

The character is **Kairo (廻路)**, an original drawn entirely in code (`neon/wall/girl.py`). She watches the sky
and looks at you now and then. Remove the `"girl"` section of a palette to get the plain target ring instead.

| Neon | Neon White |
|---|---|
| ![](docs/kairo.jpg) | ![](docs/kairo-white.jpg) |

Four more original scenes: **星鯨 Star Whale**, **終電 Last Train**, **守護機 Sleeping Giant**, **屋上 Rooftop Noon**.
Render them once with `python3 neon/wall/scenes.py all` and they join the `$mod+Shift+w` rotation.

![](docs/scenes.jpg)

`wallpaper add` takes your own GIFs, videos and images (add `--fit` to avoid cropping), and **`$mod+Shift+w`** steps
through them. You can also drop files into `Wallpapers/Neon` in your pictures folder: the key picks up new ones.
They are converted into `~/.local/share/neon/wall/library/`, outside this repo.

### Firefox

![](docs/firefox.jpg)

```sh
~/.config/i3/neon/apps/firefox.py setup    # once, then restart Firefox
~/.config/i3/neon/apps/firefox.py remove   # take it out again
```

Adds one `@import` line to `userChrome.css` and `userContent.css` in your default profile; your own rules stay.
It follows the theme switcher, but Firefox only reads these files when it starts, so restart it after switching.
Websites are not restyled. Made for Firefox 162; a big Firefox redesign can break parts of it.

### Obsidian

![](docs/obsidian.jpg)

```sh
~/.config/i3/neon/apps/obsidian.py install   # adds the theme "Denno Neon" to your vaults
~/.config/i3/neon/apps/obsidian.py remove
```

Then pick **Denno Neon** in Settings > Appearance. Its dark version is Neon, its light version Neon White.
With the base colour scheme on "Adapt to system" it follows the theme switcher. Made for Obsidian 1.15.

## Make your own theme

1. Copy `neon/palettes/neon.json` to `neon/palettes/my-theme.json` and change the colours.
   `"scheme"` is `dark` or `light`; the `"wall"` part is for the wallpaper.
2. `python3 neon/wall/render.py my-theme` (add `--preview /tmp/x.png` first to try it out).

It shows up in the menu by itself.

## Layout

```
neon/palettes/    one JSON file per theme: every colour lives here
neon/templates/   i3, eww, dunst, picom + shader, rofi: rendered with the palette
neon/apps/        GTK 3/4, Kvantum and KDE theme generator, and the switcher that restores your own
neon/launcher/    launcher, window list, power menu and theme menu
neon/wall/        wallpaper renderer and player (pauses when windows cover it)
neon/desktop/     dashboard scripts and audio visualizer (empty workspaces only)
neon/bar/         helper scripts of the bar
neon/theme        the switcher · neon/neon starts and stops everything
```

Generated files go to `~/.local/share/neon/`. After editing a template or palette, run `theme reload`.
