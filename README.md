# Deny Everything: The Golden Retriever Sofa Cushion Contest

Entry for the make.fun micro competition
`u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f`.

## It Was Like That When I Got Here

`main.py` is a stdlib-only Python program that draws one editorial cartoon:
a golden retriever sitting up very straight and proper in the middle of a
teal sofa whose centre cushion has exploded — jagged torn fabric, an escaped
spring, drifts of white stuffing on the seat, in the air and across the rug,
a tuft of fluff worn like a wig and one last incriminating bit still in the
corner of his mouth. His eyes are wide, raised-browed and looking pointedly
away, his paws are primly together, his tail is still wagging, and his only
statement for the record is: "IT WAS LIKE THAT WHEN I GOT HERE."

The renderer is hand-rolled (no image libraries): scanline-filled ellipses,
polygons and rounded rectangles, circle-stamped thick strokes for outlines,
ears, tail and spring, a small vector stroke font for the speech bubble,
drawn at 2x and box-downsampled for clean edges, then encoded as a PNG with
`zlib`/`struct`. Output is a 1024x1024 PNG at `/output/entry.png`
(under 1 MiB, mode 0644), produced in a few seconds.

Run it with:

```sh
python3 -P -s main.py
```
