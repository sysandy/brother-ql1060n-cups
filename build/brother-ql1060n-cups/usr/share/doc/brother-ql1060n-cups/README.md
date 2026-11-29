# brother-ql1060n-cups

An open-source, 64-bit-clean CUPS driver for the **Brother QL-1060N**. It replaces
Brother's 32-bit LPR driver and CUPS wrapper. It needs only Debian packages:
`python3`, `python3-pil`, `poppler-utils`, `cups`, `cups-filters`.

Supported rolls:

| `Roll=`   | Width  | Rolls                                              | Printable width |
|-----------|--------|----------------------------------------------------|-----------------|
| `DK2214`  | 12 mm  | DK-2214                                            | 9.0 mm  |
| `DK2210`  | 29 mm  | DK-2210, DK-2211                                   | 25.9 mm |
| `DK2225`  | 38 mm  | DK-2225                                            | 35.0 mm |
| `DK2223`  | 50 mm  | DK-2223                                            | 46.9 mm |
| `DKN5224` | 54 mm  | DK-N5224                                           | 50.0 mm |
| `DK2205`  | 62 mm  | DK-2205 (all colours), DK-2212, DK-2113, DK-2606, DK-4205, DK-4605 | 58.9 mm |
| `DK2243`  | 102 mm | DK-2243                                            | 98.6 mm |
| `DK1201`  | 29 × 90 mm die-cut | DK-1201                                | 25.9 × 83.9 mm |

All the continuous rolls print at any length, with a 25 mm minimum. `Roll=` also
accepts the other DK numbers of a width, with or without the dash (`DK2212`,
`DK-2606`, `DK2211` …). Rolls of the same width print identically, so the
colour or material doesn't matter.

**Not supported by the QL-1060N hardware:** DK-2246 (103 mm, QL-1100 series
only) and DK-2251 (black/red, QL-800 series only).

## How it works

```
PDF ──► brother-ql1060n ──► socket://printer:9100
        (pdftoppm 300 dpi, no anti-aliasing → 1-bit → QL raster commands)
```

* PDFs go **directly** to the filter (no rescaling by `pdftopdf`), so a
  `glabels-3-batch` PDF prints 1:1. On continuous tape, **the PDF page length is
  the label length**.
* Other formats (text, images, PostScript) go through the normal cups-filters
  chain to PDF first.
* The **loaded roll** is the `Roll` option, not the page size. The filter refuses
  a job whose page doesn't fit the roll (±3 mm) instead of wasting labels.
* Landscape designs (90 × 29 mm, 100 × 62 mm …) are rotated automatically.
* The page includes the label's non-printable margins (1.5 mm each side, 3 mm at each
  end) exactly as in gLabels' Brother templates. Keep content inside them.

## Compatibility

The job format matches what Brother's own QL-1060N driver sends: 350-byte
invalidate, `ESC @`, `ESC i a 1`, then per label `ESC i z` (flags 0x8E),
`ESC i M`, `ESC i A`, `ESC i K`, `ESC i d`, `M 2` and PackBits-compressed
rows. `make test` re-encodes a job captured from P-touch Editor on macOS
(`tests/data/brother-mac-dk2212.bin`) and requires identical bytes.

## Build and install

```sh
make test          # self-checks
make deb           # -> brother-ql1060n-cups_1.2.0_all.deb
sudo apt install ./brother-ql1060n-cups_1.2.0_all.deb
```

## Create queues

The printer listens for raw jobs on TCP 9100. A single queue, whose `Roll` option
you change when you swap rolls, is the simplest setup:

```sh
PPD=/usr/share/ppd/brother-ql1060n/Brother-QL-1060N.ppd
sudo lpadmin -p QL1060N -E -v socket://<printer-ip>:9100 -P $PPD -o Roll=DK2205
```

If you swap between a few rolls often, you can instead create one queue per roll
and print to the matching one:

```sh
sudo lpadmin -p QL1060N-62  -E -v socket://<printer-ip>:9100 -P $PPD -o Roll=DK2205
sudo lpadmin -p QL1060N-102 -E -v socket://<printer-ip>:9100 -P $PPD -o Roll=DK2243
sudo lpadmin -p QL1060N-29  -E -v socket://<printer-ip>:9100 -P $PPD -o Roll=DK1201 -o PageSize=DK1201
```

## Switching rolls

The printer can't tell the computer which roll is loaded. The queue's `Roll` option
**must** match the roll in the printer. If it doesn't, the printer rejects the
job and its LED blinks red. The filter also refuses a job whose page size
doesn't fit the selected roll, and logs why in `/var/log/cups/error_log`.

1. **Swap the roll** in the printer and close the cover.

2. **Tell the queue** which roll is now loaded (see the roll table for the value):

   ```sh
   sudo lpadmin -p QL1060N -o Roll=DK2243        # e.g. now loaded: 102 mm DK-2243
   ```

   For a die-cut roll, set the matching page size too:

   ```sh
   sudo lpadmin -p QL1060N -o Roll=DK1201 -o PageSize=DK1201
   ```

3. **Check** the setting (the current value is marked with `*`):

   ```sh
   lpoptions -p QL1060N -l | grep Roll
   ```

4. **Use a template of the new width** in gLabels. For example, *Brother
   DK-2243 Auto Landscape* from the `brother-glabels-templates` project, or
   any template as wide as the tape.

To print a single job on a different roll without changing the queue default,
override the roll per job:

```sh
lp -d QL1060N -o Roll=DK2214 label.pdf
```

**If the LED blinks red after a job:** the roll or the setting doesn't match, or
the roll is jammed or used up. Fix the cause, then clear the error by opening and
closing the roll cover. Power-cycle the printer if that doesn't clear it. Check
for stuck jobs with `lpstat -o QL1060N` and remove them with `cancel -a QL1060N`.
CUPS stops the queue after a failed job, so re-enable it with
`cupsenable QL1060N` before printing again.

**After upgrading this package:** CUPS keeps its own copy of the PPD for each
queue, so new roll choices only appear after you refresh it. Then set the roll
again:

```sh
sudo lpadmin -p QL1060N -P /usr/share/ppd/brother-ql1060n/Brother-QL-1060N.ppd -o Roll=DK2205
```

## gLabels

* **DK-1201**: use the built-in template *Brother DK-1201* (82 × 255 pt).
* **Continuous tape, auto length** (like P-touch Editor): use the *Brother
  <roll> Auto Landscape* (text runs along the tape) or *Auto Portrait* (text
  runs across it) template for the tape width: DK-2214, DK-2210, DK-2225,
  DK-2223, DK-N5224, DK-2212 or DK-2243. These come from the separate
  `brother-glabels-templates` project, not this package. Put content anywhere
  on the 300 mm canvas. With the default `BrLength=Fit`, the filter trims each
  label to its content, so every merge record gets its own length. The printer
  adds 3 mm of blank tape at each end; `BrEndMargin` adds more.
* **Continuous tape, fixed length**: any template as wide as the tape (e.g.
  62 × 100 mm), printed with `-o BrLength=Page`, or set that as the queue default.

```sh
glabels-3-batch -o /tmp/labels.pdf labels.glabels   # or -i data.csv for merges
lp -d QL1060N /tmp/labels.pdf
```

Each PDF page is one label. With merges, each record's label is cut separately.

## Options

| Option     | Values               | Default  |
|------------|----------------------|----------|
| `Roll`     | see the roll table   | `DK2205` (62 mm) |
| `BrLength` | `Fit`, `Page`        | `Fit` (continuous tape: trim to content) |
| `BrEndMargin` | `0mm`, `2mm`, `5mm`, `10mm` | `0mm` (extra blank at each end when fitting) |
| `BrCut`    | `True`, `False`      | `True` (cut after each label) |
| `BrDither` | `True`, `False`      | `False` (hard threshold, best for text and barcodes) |

Per job: `lp -d QL1060N-62 -o BrCut=False file.pdf`.
`-n N` copies work. On the direct PDF path, `page-ranges` is ignored.

## Debugging

```sh
# Run the filter by hand and decode what it would send:
PPD=$PPD CONTENT_TYPE=application/pdf \
  /usr/lib/cups/filter/brother-ql1060n 1 me t 1 "Roll=DK1201" labels.pdf > job.bin
python3 -I tests/decode_raster.py job.bin /tmp/preview   # writes /tmp/preview-N.png
# Send it directly, bypassing CUPS:
nc -q 2 <printer-ip> 9100 < job.bin
```

CUPS logs filter messages to `/var/log/cups/error_log` (set `LogLevel debug`
with `cupsctl --debug-logging` for more).

## Adding rolls

Add an entry to `ROLLS` in `brother-ql1060n` and a `Roll` choice to the PPD, then add the roll to the table above.
Values for other DK rolls are in brother_ql's `labels.py`: total and printable
dots at 300 dpi, right offset, and feed margin.
