# F039 — `DeleteObject` works, and the trace proves the host sent it

**Date:** 2026-11-09, 23:27 · **Experiment:** 28 · **Camera:** `PC SHOOT FIXED`, `usb:003,003`
**Writes to the camera:** one `0x100B DeleteObject` for one nominated object. No property
written, no setting changed, no card operation.

---

## Task

The stranded frame from `F037` was sitting in the camera's host-buffer storage. The owner
asked for it to be deleted — which also exercises the one file operation this project has
carried as **advertised, never exercised** in both the capability matrix and `F022` §1.

The gate the matrix sets is *"only against a frame the owner nominates"*, and that was
satisfied explicitly before anything was sent.

## Method

One object, by folder and index, with a debug trace so the question is not only what the
camera answered but **whether the host sent anything** (`D049`):

```
xt1-gphoto2 --folder /store_10000001 --delete-file 1 --debug
xt1-gphoto2 --list-files                    # before and after
xt1-gphoto2 --get-config shuttercounter     # before and after
```

## Results

### 1. The host really did send `0x100B`, and the camera accepted it

```
gp_camera_file_delete       : Deleting file 'DSCF0001.jpg' in folder '/store_10000001'...
0.442691 ptp_usb_sendreq    : Sending PTP_OC 0x100b (Delete object) (0x1,0x0) request...
0.442772 ptp_usb_getresp    : Reading PTP_OC 0x100b (Delete object) response...
```

No refusal follows the response read. `0x100B` carries the object handle `0x1` and format
`0x0`, which is what the photograph's handle was. Exit code 0, about 300 ms.

### 2. The object is gone

```
before : There is 1 file in folder '/store_10000001'.  #1 DSCF0001.jpg  2958 KB
after  : There is no file in folder '/store_10000001'.
         There is no file in folder '/store_10000002'.
```

The host-side copy is untouched — **3 027 981 bytes** still in the log directory. Deletion
reached the camera's storage, not this computer's files.

### 3. It does not actuate and it does not disturb the counter

`48862` before, `48862` after, and `d154>>16` agrees. Deleting a frame is not an exposure,
which matters because the counter is the project's witness.

### 4. A refusal in the same trace, which makes the silence mean something

Two property writes fired by libgphoto2's capture wrapper came back refused:

```
0x137742 PTP_OC 0x1016 receiving resp failed: PTP Device Busy (0x2019)   # 0xd38c
0.139108 PTP_OC 0x1016 receiving resp failed: PTP Device Busy (0x2019)   # PriorityMode
```

That is the **positive control** the absence of a `0x100B` refusal needs (`D067`): this
trace does show a camera refusing something, with a response code, so "nothing was printed
after `0x100b`" is evidence of acceptance rather than of a blind instrument.

**Those busy refusals are not a symptom.** The same `0x2019` on `0x1016` appears in seven
earlier sessions (both `exp-07` runs on 9 November, `exp-09`, `exp-15`, `exp-16`, `exp-24`),
and never once on `0x100B`. They are routine on this body and were nearly misread as a
freeze signature on the night the screen went dark (`F038`).

### 5. A correction: "never exercised" was too strong

`F022` §1 and the capability matrix both say deletion has never been exercised. `exp-03`'s
log from 4 November proves otherwise:

```
New file is in location /store_10000001/DSCF0001.jpg on the camera
Saving file as .../frame-iso400.jpg
Deleting file /store_10000001/DSCF0001.jpg on the camera
```

That is `--capture-image-and-download` performing its implicit delete after a successful
download — presumably the whole reason frames never accumulated in the first week. So the
operation had been **issued** repeatedly; what had never happened is an explicit,
traced, verified deletion of a chosen object. The matrix row was overstated, and the
evidence for it was in a log this project already had.

## Evidence

`protocol/usb-ptp/logs/exp-28-delete-object-20261109-232700/`:
`00-preamble.txt`, `01-before.txt`, `02-delete-debug.txt`, `03-after.txt`, `04-verdict.txt`.
Host copy: `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/frames/DSCF0001.jpg`.

## Confidence

| claim | label |
|---|---|
| the host issued `0x100B` | **Confirmed** — trace line |
| the camera accepted it and the object is gone | **Confirmed** — list before/after |
| deletion does not move the actuation counter | **Confirmed** — both instruments |
| the host-side copy was untouched | **Confirmed** — size unchanged |
| `0x100B` on a **card-resident** object from a tethered session | **Unknown** — not reached; `FIXED` exposes `Still` only |
| deletion replaces the dead delete button *in the field* | **not claimed** — needs the accessory |

## Limitations

- **One object, one storage.** `PC SHOOT FIXED` exposes `Still` (host buffer), not
  `External Memory`. The card was never touched, so the accessory-relevant version is still
  open.
- The object had been written by us minutes earlier, in the same session.
- `n = 1`. A single success says the operation works; it does not bound failure modes.
- Card-resident deletion needs `MTP(PTP)` and a card object the owner nominates.

## Next action

1. In `MTP(PTP)`, with a card object the owner nominates, repeat this with the same trace.
   That is the version the accessory would need, and it is the one `F022` §1 leaves open.
2. Fold the corrected status into the capability matrix — done in the same commit as this
   finding.
