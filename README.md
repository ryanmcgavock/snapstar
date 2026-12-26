# snapstar

**Five stars, low effort.**

A small, dark, keyboard-driven (or AI-driven) photo importer, culler, rater,
tagger, rotater, cropper and exporter for Linux. Import a camera card into
monthly folders, give each photo 1-5 stars or reject it, then export the best
ones at the right size for sharing.

Better yet: Too lazy even to press the keys? Have an agent do it with the
[MCP](#ai-apps)!

Taglines that didn't survive the cull:

- *For photographers who peaked at the shutter button.*
- *Straight out of the camera, straight to Grandma.*

## Hello!

Thanks for checking out my first public app! Like for many people, AI is opening
some doors for me in terms of the things I want to make.

I'm just as lazy with editing photos as I am with writing code, and I'm pretty
content with low quality JPEGs straight out of my camera. I want to quickly cull,
rate, edit and share photos with family and friends, without having to spend much
time at my PC. Hopefully this app helps others do the same, and save some of their own tokens.

Feel free to use or modify to suit your own needs. Cheers, and happy holidays!



> **AI-generated software.** The code, tests and documentation here were written
> by Claude, Anthropic's AI model, at the owner's direction. It is in the public
> domain and free for anyone to use, change, share or sell, with no conditions.
> It comes with no warranty, so try it on copies first if your photos are precious.

![snapstar's grid view, shown with generated sample images](docs/grid.png)

- One Python file, using GTK 3 and Pillow
- Imports from a card or folder, checks every copy and skips what it already has
- Grid, single photo, filmstrip, compare 2 and compare 4
- Select several photos and rate, reject or tag them in one step
- Rotates and mirrors in batches, and crops, without touching the originals
- Exports resized copies for Google Photos, web pages, email or Instagram
- Works with AI apps such as Claude, through a built-in MCP server
- Filters by rating, tag, camera, lens, black & white or file type
- Never modifies, moves or deletes a photo
- Ratings are kept in `.xmp` files next to the photos, which darktable can read

## Install

### The lazy way

Grab a package from [Releases](https://github.com/ryanmcgavock/snapstar/releases)
and double-click it, or:

```sh
sudo apt install ./snapstar_*_all.deb     # Mint 22, Ubuntu 24.04, Debian 13 or newer
sudo dnf install ./snapstar-*.noarch.rpm  # Fedora
```

> **Quality control notice:** the author is too lazy to test these properly. They
> really should work, and "really should" is doing some heavy lifting there. If one
> doesn't, [say so](https://github.com/ryanmcgavock/snapstar/issues), or take the
> slightly less lazy way below.

### The slightly less lazy way

On Mint, Ubuntu or Debian:

```sh
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pil
git clone https://github.com/ryanmcgavock/snapstar.git
cd snapstar
./install.sh
```

This copies `snapstar` to `~/.local/bin` and adds it to the applications menu.
Switching to a package later? Remove this copy first, or it will keep winning:

```sh
rm ~/.local/bin/snapstar ~/.local/share/applications/snapstar.desktop
```

### Rolling your own

`./package.sh` builds both packages into `dist/`, or just one with
`./package.sh deb` or `./package.sh rpm`. The tools it needs are listed at the
top of the script.

## Use

```sh
snapstar ~/Pictures/2026-12
```

Without a folder, it opens the newest `YYYY-MM` folder in your library, which is
your Pictures folder unless you change it. `snapstar --import` starts with the
import window. It shows the JPEG, PNG, WebP and TIFF files directly inside that folder, ordered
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
| `A` | Move to the next photo after rating, or stay (the default) |
| `T` | Add or remove tags |
| `Shift` + `T` | Add the last tags again |
| `D` | Edit creator and copyright |
| `R` / `Shift` + `R` | Rotate right / left |
| `H` / `Shift` + `H` | Mirror / flip upside down |
| `K` | Crop |
| `S`, or `Ctrl` + click | Add a photo to the selection, or take it out |
| `Shift` + arrows, or `Shift` + click | Select a range |
| `Ctrl` + arrows | Move without losing the selection |
| `Ctrl` + `A` / `Esc` | Select everything shown / nothing |
| Arrows, `Page Up`, `Page Down`, `Home`, `End` | Move |
| `Enter` | Single photo / back |
| `G` | Grid (`+` and `-` change the size) |
| `F` | Filmstrip |
| `C` / `V` | Compare 2 / compare 4 |
| `Z` | Zoom to 100%, drag to pan |
| `Shift` + `1` - `5` | Show only that many stars or more |
| `Shift` + `X` / `N` / `Shift` + `0` | Show rejected / not rated / everything |
| `E` | Export copies for sharing |
| `M` | Show or hide photo details |
| `Ctrl` + `I` | Import from a card or folder |
| `Ctrl` + `,` | Options |
| `O` | Open another folder |
| `I` / `F11` | Hide or show the bars / full screen |
| `?` | Show the keys |
| `Q` | Quit |

## Import

Pick a camera card or any folder, check the preview, then import. A card that
is plugged in but not mounted is listed too, and is mounted when you pick it. Photos, raw
files and videos are copied into a folder per month by the date they were taken.
The card is only read, and each copy is compared with its original.

Photos are sorted into your library, or you can pick the folder that is open or any
other one, and they all go straight into it.

Importing an event? Give it a name, and its photos get one folder inside the
month, such as `2026-12/Family Christmas`. If they span two months, it goes in the
one with the most photos.

Options has other folder structures (such as year, day, camera or none), or you
can write your own: `%Y/{camera}/%m` gives `2026/X100T/12`. It can also put the
date and time in front of file names. New photos get your name and a copyright
notice, such as `© 2026 Your Name`, plus any tags you like. Change or empty
those in Options. They go in the `.xmp` file beside each photo, never in the
photo.

snapstar remembers what it has imported in `~/.local/share/snapstar`, so photos
you have since moved to another drive are not imported again. It also skips
photos that are already anywhere in your library, even under another name, by
comparing their contents. If two different photos share a name, both are kept. Raw files and videos are imported but not
shown in the grid.

## Several photos at once

Select photos in the grid or a compare view, then rate, reject, tag, credit,
rotate or mirror them as you would a single one. Right-click works too. Undo takes back the whole
step. In the single photo and filmstrip views, changes only ever apply to the
photo you are looking at.

## Tags

Press `T`, type one or more tags with commas between them, then `Enter`. Tags
already used in the folder can be ticked with the mouse. The Filter menu can show
one tag, or photos with no tags.

## Rotate, mirror and crop

These are saved in the `.xmp` file and applied when showing and exporting a
photo, so the photo itself never changes and "Back to the original" always works.

Press `K` to crop the current photo. Drag the edges or corners, drag inside to
move the box, or drag outside it to draw a new one. The buttons at the top set a
shape, such as square or 4:5, and so does `A`. `Enter` or a double-click saves,
and `Esc` cancels.

Other programs, including darktable, don't see these edits, except in exported
copies. snapstar doesn't show edits made in darktable either.

## Export

Press `E` to make copies of the selected photos, those with 3 or more stars, or
everything shown. Presets:

| Preset | Size | JPEG quality |
|---|---|---|
| Google Photos | up to 16 MP, the limit for its Storage saver | 90 |
| Web page | 2048 px on the longest side | 85 |
| Email and messages | 1600 px on the longest side | 80 |
| Instagram | 1080 px wide, not cropped | 90 |
| Original files | unchanged | |
| Custom | your choice | your choice |

You can leave out the location, or all camera details. Creator and copyright are
written into the copies unless you remove everything. Photos are never enlarged.

Copies go in `export` inside the photo folder, in a folder for each preset, such as
`for email` or `for email (no location)`.
You can export again after picking more photos: copies already there are kept,
and made again only if you have since rotated, cropped or otherwise changed the
photo in snapstar. Copies you edited yourself are never replaced. If you lower a
rating later, its copy stays until you delete it.

## AI apps

`snapstar --mcp` is a small [MCP](https://modelcontextprotocol.io) server, so an
AI app can press the keys for you.
In Claude Code:

```sh
claude mcp add snapstar -- snapstar --mcp
```

Claude Desktop and most other apps have a settings file for this instead:

```json
{"mcpServers": {"snapstar": {"command": "snapstar", "args": ["--mcp"]}}}
```

If the app can't find it, use the full path that `which snapstar` prints.

Things to ask for, cheapest first. These only need ratings, tags and dates:

- **Import:** *Import my card as the event "Family Christmas" and tag it all "family".*
- **Export:** *Resize my December picks for email, without the location.*
- **Batch fixes:** *Turn everything tagged "sideways" to the left.*
- **Find:** *Which 5-star photos did I take with the Ricoh last month?*
- **Tidy up tags:** *Merge "xmas" and "Christmas" into one tag.*
- **Look back:** *Which months have I not rated yet? Which camera gets my best photos?*
- **Year in review:** *Export every 5-star photo from this year for a photo book.*

These need it to look at the pictures, which costs more, and its taste is its own:

- **First cull:** *Suggest which blurry ones to reject, and the best of each burst.*
- **Tag by content:** *Tag every photo that has a dog in it.*
- **Straighten out:** *Find the sideways photos and turn them upright.*
- **Crop:** *Crop my picks to squares, keeping the people in the frame.*
- **Tell the story:** *Write captions for the family album.*
- **Choose:** *Pick ten that tell the story of the day, and export them for Grandma.*

What it can and can't do:

- Originals stay untouched, as always, and it can't delete anything.
- It only sees and changes photos in your library. Importing can also read any
  card or folder you name, and exporting writes only to `export` folders.
- It can undo its own changes until the AI app closes.
- **When it looks at your photos, they are sent to the company behind your AI.**
  That also uses far more tokens than ratings, tags and dates do.
- It never passes on the location saved in a photo, and leaves it out of exported
  copies unless you ask. Exact copies ("original") keep everything.

An open snapstar window updates by itself, so you can watch the stars appear.

## Ratings, tags and darktable

`IMG.JPG` gets `IMG.JPG.xmp`, the same naming darktable uses. If that file
already exists, only its rating or tags change and any darktable edits stay as they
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
