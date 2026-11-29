#!/usr/bin/python3
"""
Tests for the brother-ql1060n filter.

  python3 -I tests/test_filter.py

Includes a byte-for-byte comparison against a job captured from Brother's
own macOS driver (tests/data/).
"""
import importlib.machinery
import importlib.util
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
FILTER = os.path.join(HERE, "..", "brother-ql1060n")

sys.dont_write_bytecode = True     # don't leave __pycache__ behind
loader = importlib.machinery.SourceFileLoader("brql", FILTER)
spec = importlib.util.spec_from_loader("brql", loader)
brql = importlib.util.module_from_spec(spec)
loader.exec_module(brql)

failures = 0


def check(name, cond, detail=""):
    global failures
    print("%-58s %s" % (name, "ok" if cond else "FAIL " + detail))
    if not cond:
        failures += 1


def design(w, h):
    """A B/W test pattern with an asymmetric mark so mirroring shows."""
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=0, width=3)
    d.rectangle([5, 5, w // 3, h // 5], fill=0)            # top-left block
    for x in range(10, w - 10, 14):                         # barcode-ish bars
        d.rectangle([x, h // 2, x + 6, h // 2 + 60], fill=0)
    return im


def page_for(roll, im_printable, length_rows=None):
    """Embed a printable-area image in a full-label page (white margins)."""
    tw, tl = roll["total"]
    pw, _ = roll["printable"]
    hm = (tw - pw) // 2
    if roll["mtype"] == brql.DIE_CUT:
        vm = (tl - roll["printable"][1]) // 2
        page = Image.new("L", (tw, tl), 255)
    else:
        vm = roll["feed"]
        page = Image.new("L", (tw, im_printable.size[1] + 2 * vm), 255)
    page.paste(im_printable, (hm, vm))
    return page


# --- 1. geometry self-checks ------------------------------------------------
dk1201 = brql.ROLLS["DK1201"]
dk2212 = brql.ROLLS["DK2205"]

bm, rows = brql.page_to_bitmap(page_for(dk1201, design(306, 991)), dk1201)
check("DK1201: bitmap is head width x 991 rows", bm.size == (1296, 991) and rows == 991)

# gLabels renders 82x255pt as 342x1063 at 300 dpi
g = Image.new("L", (342, 1063), 255)
bm, rows = brql.page_to_bitmap(g, dk1201)
check("DK1201: gLabels-size page (342x1063) accepted", rows == 991)

# landscape 90x29 template is rotated
bm, rows = brql.page_to_bitmap(Image.new("L", (1063, 342), 255), dk1201)
check("DK1201: landscape page auto-rotated", rows == 991)

bm, rows = brql.page_to_bitmap(page_for(dk2212, design(696, 1100)), dk2212)
check("DK2212: page length preserved (1100 printable rows)", rows == 1100)

bm, rows = brql.page_to_bitmap(Image.new("L", (732, 100), 255), dk2212)
check("DK2212: very short label padded to minimum", rows == brql.MIN_ROWS)

bm, rows = brql.page_to_bitmap(Image.new("L", (1181, 732), 255), dk2212)
check("DK2212: landscape 100x62 page auto-rotated", rows == 1181 - 70)

for roll, im, what in ((dk1201, Image.new("L", (732, 1181), 255), "62mm page on DK1201"),
                       (dk2212, Image.new("L", (342, 1063), 255), "29mm page on DK2212"),
                       (dk1201, Image.new("L", (342, 600), 255), "29x50 page on DK1201")):
    try:
        brql.page_to_bitmap(im, roll)
        check("rejects " + what, False, "no error raised")
    except brql.FilterError:
        check("rejects " + what, True)

# auto length (fit to content) on continuous tape
long_page = Image.new("L", (732, 3543), 255)                  # 62 x 300 mm portrait
ImageDraw.Draw(long_page).rectangle([100, 200, 600, 699], fill=0)  # 500 rows of ink
_, rows = brql.page_to_bitmap(long_page, dk2212, fit=True)
check("fit: 62x300 page trimmed to its 500 ink rows", rows == 500, str(rows))
_, rows = brql.page_to_bitmap(long_page, dk2212, fit=True, extra_margin=24)
check("fit: extra margin adds dots at both ends", rows == 548, str(rows))
_, rows = brql.page_to_bitmap(long_page, dk2212, fit=False)
check("fit off: page length kept", rows == 3543 - 70, str(rows))
land = Image.new("L", (3543, 732), 255)                        # 300 x 62 mm landscape
ImageDraw.Draw(land).rectangle([60, 300, 1259, 400], fill=0)   # text along the tape
_, rows = brql.page_to_bitmap(land, dk2212, fit=True)
check("fit: landscape design trimmed along the tape (1200 rows)", rows == 1200, str(rows))
tiny = Image.new("L", (732, 3543), 255)
ImageDraw.Draw(tiny).rectangle([100, 1000, 600, 1049], fill=0)
bm, rows = brql.page_to_bitmap(tiny, dk2212, fit=True)
check("fit: short content padded to printer minimum", rows == brql.MIN_ROWS, str(rows))
_, rows = brql.page_to_bitmap(Image.new("L", (732, 3543), 255), dk2212, fit=True)
check("fit: blank page left at page length", rows == 3543 - 70, str(rows))
_, rows = brql.page_to_bitmap(Image.new("L", (342, 1063), 255), dk1201, fit=True)
check("fit: ignored for die-cut DK1201", rows == 991, str(rows))

# every continuous roll: geometry, placement on the head, media info
for key, roll in brql.ROLLS.items():
    if roll["mtype"] != brql.ENDLESS:
        continue
    tw, pw = roll["total"][0], roll["printable"][0]
    page = Image.new("L", (tw, 600), 255)
    hm = (tw - pw) // 2
    page.putpixel((hm, 100), 0)                    # leftmost printable dot
    page.putpixel((hm + pw - 1, 100), 0)           # rightmost printable dot
    bm, rows = brql.page_to_bitmap(page, roll)
    left = brql.HEAD_DOTS - pw - roll["offset_r"] - brql.MODEL_OFFSET_R
    cols = [x for x in range(brql.HEAD_DOTS) if bm.getpixel((x, 100 - roll["feed"]))]
    mirrored = sorted(brql.HEAD_DOTS - 1 - c for c in cols)
    good = (left >= 0 and mirrored == [left, left + pw - 1] and rows == 600 - 70)
    cmd = brql.page_commands(roll, rows, 0, True, True, bm)
    good &= cmd[3:7] == bytes([0x8E, 0x0A, roll["tape_mm"][0], 0])
    check("%-7s %3dmm: printable %4d dots at head %4d..%4d" % (key, roll["tape_mm"][0], pw, left, left + pw - 1),
          good, "cols %s rows %d" % (mirrored, rows))
    # a page of a different roll's width must be refused
    other = 732 if tw != 732 else 342
    try:
        brql.page_to_bitmap(Image.new("L", (other, 1000), 255), roll)
        check("%-7s rejects a %dmm-wide page" % (key, round(other * 25.4 / 300)), False)
    except brql.FilterError:
        check("%-7s rejects a %dmm-wide page" % (key, round(other * 25.4 / 300)), True)

# every die-cut roll: exact printable length, corner placement, media info
for key, roll in brql.ROLLS.items():
    if roll["mtype"] != brql.DIE_CUT:
        continue
    (tw, tl), (pw, pl) = roll["total"], roll["printable"]
    hm, vm = (tw - pw) // 2, (tl - pl) // 2
    page = Image.new("L", (tw, tl), 255)
    page.putpixel((hm, vm), 0)                      # first printable dot
    page.putpixel((hm + pw - 1, vm + pl - 1), 0)    # last printable dot
    bm, rows = brql.page_to_bitmap(page, roll)
    left = brql.HEAD_DOTS - pw - roll["offset_r"] - brql.MODEL_OFFSET_R
    m = lambda x: brql.HEAD_DOTS - 1 - x
    good = (rows == pl and 0 <= left and left + pw <= brql.HEAD_DOTS
            and bm.getpixel((m(left), 0)) and bm.getpixel((m(left + pw - 1), pl - 1))
            and sum(1 for v in bm.getdata() if v) == 2)
    cmd = brql.page_commands(roll, rows, 0, True, True, bm)
    good &= cmd[3:7] == bytes([0x8E, 0x0B, roll["tape_mm"][0], roll["tape_mm"][1]])
    check("%-7s %3dx%-3dmm: %4dx%-4d dots at head %4d" % (key, *roll["tape_mm"], pw, pl, left),
          good, "rows %d" % rows)
    try:
        brql.page_to_bitmap(Image.new("L", (tw, tl + 200), 255), roll)
        check("%-7s rejects a page 17mm too long" % key, False)
    except brql.FilterError:
        check("%-7s rejects a page 17mm too long" % key, True)

# old/alternative roll names, through the whole filter
import subprocess, tempfile
with tempfile.TemporaryDirectory() as tmp:
    pdf = os.path.join(tmp, "l.pdf")
    Image.new("L", (732, 600), 255).save(pdf, resolution=300)
    for name in ("DK2212", "DK-2212", "dk2606", "DK2205"):
        r = subprocess.run([sys.executable, "-I", FILTER, "1", "u", "t", "1", "Roll=" + name, pdf],
                           capture_output=True, env=dict(os.environ, CONTENT_TYPE="application/pdf", PPD=""))
        i = r.stdout.find(b"\x1B\x69\x7A")
        check("Roll=%s accepted as 62mm continuous" % name,
              r.returncode == 0 and i > 0 and r.stdout[i + 5] == 62, r.stderr.decode()[-120:])

# placement: a single black dot at the printable area's left edge must land
# at head column (1296 - pw - offset_r - 44) before mirroring
im = Image.new("L", (306, 991), 255)
im.putpixel((0, 0), 0)
bm, _ = brql.page_to_bitmap(page_for(dk1201, im), dk1201)
x_expected = 1296 - 1 - (1296 - 306 - 6 - 44)        # mirrored column
check("DK1201: dot lands at mirrored column %d" % x_expected,
      bm.getpixel((x_expected, 0)) == 255 and sum(1 for x in range(1296) if bm.getpixel((x, 0))) == 1)

# multi-page structure
data = brql.encode_bitmaps(dk1201, [brql.page_to_bitmap(Image.new("L", (342, 1061), 255), dk1201)] * 3)
page_len = len(brql.page_commands(dk1201, 991, 1, False, True,
                                  brql.page_to_bitmap(Image.new("L", (342, 1061), 255), dk1201)[0]))
hdr = len(brql.job_header())
ends = [data[hdr + page_len * k - 1] for k in (1, 2, 3)]
check("multi-page: FF, FF, then SUB after the last page", ends == [0x0C, 0x0C, 0x1A], str(ends))

# --- 2. byte-for-byte comparison with Brother's own driver ------------------
# tests/data/brother-mac-dk2212.bin was captured from P-touch Editor (macOS,
# Brother QL-1060N driver) printing to a fake socket printer.  Decode its
# bitmap, re-encode it with our encoder, and require identical bytes.
cap = open(os.path.join(HERE, "data", "brother-mac-dk2212.bin"), "rb").read()


def unpackbits(b):
    out, j = bytearray(), 0
    while j < len(b):
        n = b[j]; j += 1
        if n < 128:
            out += b[j:j + n + 1]; j += n + 1
        elif n > 128:
            out += bytes([b[j]]) * (257 - n); j += 1
    return bytes(out)


i = cap.index(b"\x4D\x02") + 2
rows = []
while cap[i] == 0x67:
    n = cap[i + 2]
    rows.append(unpackbits(cap[i + 3:i + 3 + n])); i += 3 + n
bm = Image.frombytes("1", (1296, len(rows)), b"".join(rows))
ours = brql.encode_bitmaps(dk2212, [(bm, len(rows))], cut=True)
if ours == cap:
    check("identical to Brother driver output (DK-2212, %d rows)" % len(rows), True)
else:
    k = next((k for k, (a, b) in enumerate(zip(ours, cap)) if a != b), min(len(ours), len(cap)))
    check("identical to Brother driver output", False,
          "differs at byte %d (len %d vs %d): ours %s / brother %s"
          % (k, len(ours), len(cap), ours[k:k + 8].hex(), cap[k:k + 8].hex()))

# packbits round-trip on awkward rows
import random
random.seed(1)
ok = True
for _ in range(500):
    row = bytes(random.choice([0, 0, 0, 255, random.randrange(256)]) for _ in range(162))
    ok &= unpackbits(brql.packbits(row)) == row
check("packbits round-trips 500 random rows", ok)

print("\n%s" % ("ALL PASSED" if failures == 0 else "%d FAILURE(S)" % failures))
sys.exit(1 if failures else 0)
