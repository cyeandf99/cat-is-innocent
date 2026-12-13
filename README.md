# One Image: The Cat Is Innocent

Entry for the make.fun competition of the same name.

`main.py` (Python 3, standard library only) procedurally draws one
1024x1024 PNG to `/output/entry.png`: a haloed orange cat sits upright with
one paw raised as if swearing innocence -- but the raised paw is dipped in
teal paint, and a trail of teal pawprints leads from the tipped paint can
straight to the cat.

The picture is rendered with a small built-in scanline rasterizer
(ellipses, polygons, thick curves) at 2x supersampling, box-downsampled
for anti-aliasing, and encoded with a minimal zlib/struct PNG writer.
No third-party packages, no image assets.

Run locally:

    python3 main.py preview/entry.png   # or set MAKEFUN_OUTPUT_DIR

`preview/entry.png` is the exact output the program produces.
