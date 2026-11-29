#!/usr/bin/python3
"""
Decode a QL raster job (as written by the filter) and print its commands.
With an output prefix, each page is also saved as PNG, un-mirrored, so you
can see exactly what would be printed.

  python3 -I tests/decode_raster.py job.bin [out-prefix]
"""
import struct
import sys

from PIL import Image

data = open(sys.argv[1], "rb").read()
prefix = sys.argv[2] if len(sys.argv) > 2 else None
i, page, rows, compressed = 0, 0, [], False


def unpackbits(b):
    out, j = bytearray(), 0
    while j < len(b):
        n = b[j]; j += 1
        if n < 128:
            out += b[j:j + n + 1]; j += n + 1
        elif n > 128:
            out += bytes([b[j]]) * (257 - n); j += 1
    return bytes(out)


def say(s):
    print("  %6d  %s" % (i, s))


while i < len(data):
    b = data[i]
    if b == 0x00:
        n = 0
        while i + n < len(data) and data[i + n] == 0:
            n += 1
        say("invalidate x%d" % n); i += n
    elif data[i:i + 2] == b"\x1B\x40":
        say("ESC @ initialise"); i += 2
    elif data[i:i + 3] == b"\x1B\x69\x61":
        say("ESC i a mode=%d" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x53":
        say("ESC i S status request"); i += 3
    elif data[i:i + 3] == b"\x1B\x69\x7A":
        f, mt, mw, ml = data[i + 3:i + 7]
        (nrows,) = struct.unpack("<L", data[i + 7:i + 11])
        say("ESC i z flags=%02x type=%02x width=%dmm length=%dmm rows=%d page=%d"
            % (f, mt, mw, ml, nrows, data[i + 11])); i += 13
    elif data[i:i + 3] == b"\x1B\x69\x4D":
        say("ESC i M autocut=%02x" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x41":
        say("ESC i A cut every %d" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x4B":
        say("ESC i K expanded=%02x" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x64":
        say("ESC i d margin=%d dots" % struct.unpack("<H", data[i + 3:i + 5])); i += 5
    elif b == 0x4D:
        compressed = bool(data[i + 1] & 0x02)
        say("M compression=%s" % ("packbits" if compressed else "off")); i += 2
    elif b in (0x67, 0x5A):
        start, nbytes = i, 0
        while i < len(data) and data[i] in (0x67, 0x5A):
            if data[i] == 0x5A:                      # Z = blank row
                rows.append(b"\x00" * 162); i += 1; continue
            n = data[i + 2]; raw = data[i + 3:i + 3 + n]; nbytes += 3 + n
            rows.append(unpackbits(raw) if compressed else raw); i += 3 + n
        print("  %6d  raster rows x%d (%d bytes/row, %d bytes sent)" % (start, len(rows), len(rows[0]), nbytes))
    elif b in (0x0C, 0x1A):
        say("print, %s" % ("FF (more pages)" if b == 0x0C else "SUB (last page)"))
        if prefix and rows:
            im = Image.frombytes("1", (len(rows[0]) * 8, len(rows)), b"".join(rows))
            im = im.transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: 255 - v)
            im.save("%s-%d.png" % (prefix, page))
        page += 1; rows = []; i += 1
    else:
        say("UNKNOWN byte %02x" % b); sys.exit(1)
print("pages: %d, total bytes: %d" % (page, len(data)))
