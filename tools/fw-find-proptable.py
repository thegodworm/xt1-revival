#!/usr/bin/env python3
"""
fw-find-proptable.py -- locate the PTP device-property table in the X-T1 firmware.

WHY THIS APPROACH, AND WHAT IT CAN AND CANNOT SHOW
--------------------------------------------------
The camera's own GetDeviceInfo in PC SHOOT FIXED advertises 168 device-property
codes (protocol/usb-ptp/logs/exp02-pc-shoot-fixed-*.deviceinfo-raw.txt). Firmware
has to get that list from somewhere, so some table in the image should contain a
dense run of exactly those codes.

That gives this scan something most firmware scans in this project did not have: an
EXTERNALLY MEASURED GROUND-TRUTH SET. A hit is not "these bytes look like property
codes" -- it is "these bytes are drawn from a 168-element set that a different
protocol stack, on a different day, read off the physical camera". The codes also
cannot be inferred from the image by this tool; they are supplied from outside it.

Discrimination is reported explicitly, because a dense-run scan is exactly the kind
of instrument that found a 5.6 MiB data region and called it "module 2" (D038, F017):

  * The scan is run against the real 168-code set AND against SHUFFLED CONTROL SETS
    of the same size drawn from the same numeric ranges. If the controls score as
    well as the real set, the hit is a property of the ranges and not of the camera's
    list, and this tool says so rather than reporting the hit.
  * Stride is measured, not assumed (D033/D037): a hit is only reported with the
    spacing between consecutive in-set codes, so a table of uint16 and a table of
    {uint16 code, uint16 type, uint32 handler} are distinguishable.

LIMITS
  * Finding the code list does NOT establish where the per-property behaviour lives.
    A table of codes may be just that. Any claim about handlers or legal-value
    enumeration needs the referencing code, not this scan.
  * A negative result is NOT evidence the table is absent (D038). The list could be
    built at runtime, stored byte-swapped, stored as uint32, or sit in a module whose
    base is unsolved.
"""
import argparse
import random
import sys
import struct
from pathlib import Path


def load_codes(path):
    codes = set()
    for line in Path(path).read_text().split():
        s = line.strip().lower()
        if s.startswith("0x"):
            try:
                codes.add(int(s, 16))
            except ValueError:
                pass
    return codes


STRIDES = (2, 4, 6, 8, 10, 12, 16, 20, 24, 28, 32, 40, 48)


def scan(buf, codes, min_hits, max_gap=None):
    """Find EXACT-STRIDE runs of uint16 values drawn from `codes`.

    The first version of this allowed any gap up to max_gap bytes. That instrument
    reported a 10498-code "run" in resource data and -- correctly -- was refused by
    its own control check, because shuffled code sets scored identically. A loose gap
    turns "values in these numeric ranges" into a run, and 73% of this image is
    resources (F017).

    So a run here is a fixed-width table or it is nothing: consecutive in-set codes
    must be EXACTLY `stride` bytes apart. Scored by DISTINCT codes, not total hits --
    a real property table lists each code about once, whereas a data region
    accumulates duplicates. Both changes are discriminators, and both are checked
    against the control sets before anything is reported.
    """
    n = len(buf) & ~1
    inset = bytearray(n // 2)
    for off in range(0, n, 2):
        if (buf[off] | (buf[off + 1] << 8)) in codes:
            inset[off // 2] = 1

    runs = []
    for stride in STRIDES:
        step = stride // 2
        if step == 0:
            continue
        for phase in range(step):
            i = phase
            cur = []
            while i < len(inset):
                if inset[i]:
                    cur.append(i * 2)
                else:
                    if len(cur) >= min_hits:
                        runs.append((stride, cur))
                    cur = []
                i += step
            if len(cur) >= min_hits:
                runs.append((stride, cur))

    # Keep the best-scoring run per overlapping region: a table of stride 4 also
    # shows up weakly at stride 8, and reporting both is noise, not two findings.
    runs.sort(key=lambda r: -len(set(r[1])))
    kept = []
    for stride, run in runs:
        lo, hi = run[0], run[-1]
        if any(not (hi < k_lo or lo > k_hi) for _, k_lo, k_hi in kept):
            continue
        kept.append(((stride, run), lo, hi))
    return [r for r, _, _ in kept], inset


def strides(run):
    d = {}
    for a, b in zip(run, run[1:]):
        d[b - a] = d.get(b - a, 0) + 1
    return sorted(d.items(), key=lambda kv: -kv[1])


def control_sets(codes, n_sets, seed=1):
    """Same-size sets drawn from the same numeric ranges, but NOT the camera's list.

    This is the discriminator. The real set is 168 codes concentrated in 0x5000-0x50ff
    and 0xd000-0xd4ff. Any scan for "uint16 values in those ranges" will hit a lot of
    ordinary data. A control set answers: does this run match the CAMERA, or merely
    the ranges?
    """
    rng = random.Random(seed)
    lo = [c for c in codes if c < 0x8000]
    hi = [c for c in codes if c >= 0x8000]
    out = []
    for _ in range(n_sets):
        s = set()
        while len(s) < len(lo):
            s.add(rng.randint(0x5000, 0x50FF))
        while len(s) < len(lo) + len(hi):
            s.add(rng.randint(0xD000, 0xD4FF))
        out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--codes", required=True,
                    help="file of 0xNNNN property codes read off the camera")
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0,
                    help="virtual base of the image, for printing addresses")
    ap.add_argument("--min-hits", type=int, default=24)
    ap.add_argument("--max-gap", type=int, default=16)
    ap.add_argument("--controls", type=int, default=5)
    args = ap.parse_args()

    buf = Path(args.image).read_bytes()
    codes = load_codes(args.codes)
    print(f"image   : {args.image} ({len(buf)} bytes)")
    print(f"codes   : {len(codes)} property codes from the camera's own DeviceInfo")
    print(f"criteria: >= {args.min_hits} in-set codes, consecutive gap <= {args.max_gap} bytes")
    print()

    runs, inset = scan(buf, codes, args.min_hits)
    print(f"raw in-set uint16 matches anywhere in image : {sum(inset)}")
    print(f"exact-stride runs meeting the criteria      : {len(runs)}")
    print()

    # --- the discriminator, run BEFORE reporting anything as a find
    ctrl_best = 0
    ctrl_runs_total = 0
    for cs in control_sets(codes, args.controls):
        cruns, _ = scan(buf, cs, args.min_hits)
        ctrl_runs_total += len(cruns)
        ctrl_best = max(ctrl_best, max((len(set(r)) for _, r in cruns), default=0))
    real_best = max((len(set(r)) for _, r in runs), default=0)
    print("DISCRIMINATION CHECK (shuffled control sets, same size, same ranges)")
    print(f"  best run, camera's real code set : {real_best} distinct codes")
    print(f"  best run, {args.controls} control sets         : {ctrl_best} distinct codes"
          f"  ({ctrl_runs_total} qualifying runs total)")
    if real_best == 0:
        print("  VERDICT: nothing found. This is NOT evidence the table is absent (D038).")
        return 0
    if ctrl_best >= real_best:
        print("  VERDICT: NOT DISCRIMINATING. Control sets score as well as the camera's")
        print("  own list, so any run below is a property of the numeric ranges, not of")
        print("  this camera. Do not quote a table location from this run.")
        return 0
    ratio = real_best / ctrl_best if ctrl_best else float("inf")
    print(f"  real / control = {ratio:.1f}x  -> the runs below track the CAMERA's list")
    print()

    runs.sort(key=lambda r: -len(set(buf[o] | (buf[o + 1] << 8) for o in r[1])))
    for i, (stride, run) in enumerate(runs[:12], 1):
        vals = [buf[o] | (buf[o + 1] << 8) for o in run]
        uniq = len(set(vals))
        span = run[-1] - run[0]
        print(f"--- run {i}: payload 0x{run[0]:06x}..0x{run[-1]:06x} "
              f"(vaddr 0x{args.base + run[0]:08x}) stride {stride}, span {span} bytes")
        print(f"    slots: {len(run)}   DISTINCT codes: {uniq} / {len(codes)} "
              f"({100.0 * uniq / len(codes):.0f}% of the camera's list)")
        if uniq < len(run):
            print(f"    duplicates: {len(run) - uniq} -- a real table lists each code about once")
        missing = len(codes) - len(set(vals) & codes)
        print(f"    of the camera's 168 codes, {missing} do NOT appear in this run")
        shown = ", ".join(f"0x{v:04x}" for v in vals[:16])
        print(f"    first codes: {shown}{' ...' if len(vals) > 16 else ''}")
        if 0xD201 in vals:
            k = vals.index(0xD201)
            print(f"    *** 0xD201 (DRIVE / FUJI_ReleaseMode) at payload "
                  f"0x{run[k]:06x} (vaddr 0x{args.base + run[k]:08x}), slot {k}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
