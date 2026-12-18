# transis-ascii

ASCII-art animations of **Transis**, the plush mascot of [Trend Portal](https://trendportal.kr), redrawn from a photo as colored text and played in a 9:16 web player.

**Live demo:** https://transis-ascii.vercel.app/?art=a (the default piece is https://transis-ascii.vercel.app, D)

## The two pieces

| Piece | What it shows |
| --- | --- |
| **D** | The plush photo redrawn as characters, with the ears composited in from a second photo angle. |
| **A** | Transis appears and greets, a portal opens behind, Transis is pulled in, and the TRENDPORTAL logo is spelled out in large letters. |

Both are generated frame by frame by a Python script and written to `web/<piece>/frames.js`. The player (`web/index.html`) is one static page with no build step and no dependencies.

## Run it

```sh
python3 -m http.server -d web 8765
# then open http://localhost:8765/        (D)
#      and http://localhost:8765/?art=a   (A)
```

## Regenerate the frames

Requires Python with `numpy` and `Pillow`. Run it from the repository root:

```sh
python3 transis_d.py     # writes web/d/frames.js
python3 transis_a.py     # writes web/a/frames.js
```

The committed `frames.js` files are reproducible: regenerating them from the committed `assets/` gives byte-identical output.

Both scripts also accept `--png out.png` (save one finished scene as an image) and `--terminal` (play in the terminal). Preview rendering loads the macOS font `Menlo`.

## Folder layout

```
transis_d.py, transis_a.py   photo -> character frames
assets/                      source photos, background-removed cutouts, the Tp icon
tools/cutout.swift           removes a photo's background with macOS Vision (runs on-device)
tools/analyze_song.py        measures a song's beat and loudness to place the logo reveal (needs librosa)
web/                         the static player and the generated frames
```

## Not included: the song

The live demo plays a short clip of a commercial song during piece A. That audio file is **not** in this repository. Without it the player still works: it runs silently on its own clock.

## Notes

- Code comments are written in Korean.
- The photos in `assets/` show the Trend Portal mascot, and `tp-icon-square.png` is the Trend Portal logo.
