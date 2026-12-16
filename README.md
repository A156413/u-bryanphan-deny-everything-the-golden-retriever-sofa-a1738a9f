# Deny Everything: The Golden Retriever Sofa Cushion Contest

Entry for the make.fun micro competition
`u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f`.

## It Was Like That When I Got Here

`main.py` is a stdlib-only Python program that draws one editorial cartoon:
a golden retriever sitting up very straight and proper in the middle of a
teal sofa whose centre cushion has exploded — jagged torn fabric, an escaped
spring, drifts of white stuffing on the seat, in the air and across the rug,
a tuft of fluff worn like a wig and one last incriminating bit still in the
corner of his mouth. His eyes are half-lidded and side-glancing under one
arched brow, one paw is raised palm-out in the universal "stop — wasn't me"
gesture while the other stays primly planted, his tail is still wagging,
and his only statement for the record is: "IT WAS LIKE THAT WHEN I GOT HERE."

## Revision

A second pass sharpened the denial: the raised palm-out paw with toe beans
to camera, half-lidded side-eye and asymmetric brows instead of wide puppy
eyes, a one-sided smirk and a single guilty sweat drop, shorter feathered
golden ears, and a tail lifted clear of the fluff so the wag reads. He now
sits sunk in a crater ring of stuffing mounded around his haunches rather
than in front of the sofa, the burst seam gained dashed stitching, every
fluff clump is seed-jittered so none repeat, the floor drifts lost their
tidy symmetry, and the rug holds physical evidence — torn fabric scraps,
popped cushion buttons and a trail of paw prints. The speech-bubble tail
was swung clear of the fluff wig so it points at the accused.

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
