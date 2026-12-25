# snapstar

A small, dark, keyboard-driven photo culler for Linux. Open a folder, give each
photo 1-5 stars or reject it, then copy the best ones into a folder to upload.

> **AI-generated software.** The code, tests and documentation here were written
> by Claude, Anthropic's AI model, at the owner's direction. It is in the public
> domain and free for anyone to use, change, share or sell, with no conditions.
> It comes with no warranty, so try it on copies first if your photos are precious.

![snapstar's grid view, shown with generated sample images](docs/grid.png)

- One Python file, using GTK 3 and Pillow
- Grid, single photo, filmstrip, compare 2 and compare 4
- Never modifies, moves or deletes a photo
- Ratings are kept in `.xmp` files next to the photos, which darktable can read

## Install

On Linux Mint, Ubuntu or Debian:

```sh
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pil
git clone https://github.com/ryanmcgavock/snapstar.git
cd snapstar
./install.sh
```

This copies `snapstar` to `~/.local/bin` and adds it to the applications menu.

## Use

```sh
snapstar ~/Pictures/2026-12
```

Without a folder, it opens the newest `YYYY-MM` folder in your Pictures folder.
It shows the JPEG, PNG, WebP and TIFF files directly inside that folder, ordered
by file date.

Everything works from the keyboard, and most of it with the mouse too: the top
bar has the views, filters and grid size, and the stars in the bottom bar are
clickable. Double-click a photo to enlarge it, and again to zoom.

| Key | Action |
|---|---|
| `1` - `5` | Stars |
| `X` | Reject |
| `0` | Clear rating |
| `U` | Undo |
| `A` | Auto-advance on / off |
| Arrows, `Page Up`, `Page Down`, `Home`, `End` | Move |
| `Enter` | Single photo / back |
| `G` | Grid (`+` and `-` change the size) |
| `F` | Filmstrip |
| `C` / `V` | Compare 2 / compare 4 |
| `Z` | Zoom to 100%, drag to pan |
| `Shift` + `1` - `5` | Show only that many stars or more |
| `Shift` + `X` / `N` / `Shift` + `0` | Show rejected / not rated / everything |
| `P` | Copy photos with 3 or more stars to `upload` inside the folder |
| `O` | Open another folder |
| `I` / `F11` | Hide or show the bars / full screen |
| `?` | Show the keys |
| `Q` | Quit |

`P` skips files that are already in `upload`. If you lower a rating later, the
copy stays there and snapstar tells you, so you can remove it yourself.

## Ratings and darktable

`IMG.JPG` gets `IMG.JPG.xmp`, the same naming darktable uses. If that file
already exists, only its rating changes and any darktable edits stay as they
are. Rejected photos have a rating of -1.

darktable reads these files when it imports a folder. For photos already in its
library, turn on "look for updated XMP files on startup" in its preferences.

## Speed

The small previews that cameras embed in their JPEGs are read first, so the
whole grid appears almost at once. Sharper thumbnails then replace them, and are
cached in `~/.cache/snapstar`, which is safe to delete at any time.

## Test

```sh
python3 -m unittest discover tests
```

## License

Public domain, under [the Unlicense](LICENSE). No permission or credit needed.
