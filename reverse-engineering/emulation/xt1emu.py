#!/usr/bin/env python3
"""
xt1emu.py — Unicorn unit-emulation harness for the X-T1 5.52 main firmware.

PURPOSE
-------
Turn static inference about the UI-state dispatcher (F068) into *executed* fact,
without touching the body. It loads the WHOLE decoded firmware image at its
image-wide virtual base and calls one function with a controlled register state,
tracing the calls it makes.

This is a RECOVERY-FREE SANDBOX: it runs on the desk, flashes nothing, and cannot
brick anything. It is the safe answer to "iterate on a firmware patch" that G3
(no recovery) otherwise forbids.

WHAT IT IS NOT
--------------
- It is NOT a full-system SoC emulation. There are no peripheral models. Reads of
  unmapped addresses (RAM globals, MMIO) are satisfied with a zero page and LOGGED,
  so a path that depends on real peripheral state will diverge. That divergence is
  visible (the peripheral-access log) and is itself information.
- A handler that spins on a hardware flag will run to the instruction cap. The cap
  firing is a result ("this path blocks on peripheral X"), not a crash.

DECODE / ADDRESSING
-------------------
Payload is stored bit-inverted (XOR 0xFF) from 0x214 (tools/fw-unpack.py). The
decoded image maps linearly: vaddr = payload_offset + 0x0123ffb8 (F060, D041).
Verified at load: decoded[0x700000:] must equal module-0x0193ffb8-main-app.bin.

USAGE
-----
  .venv-emu/bin/python reverse-engineering/emulation/xt1emu.py \
      --call 0x01ac7f50 --r0 22 --max-insns 300000

Run the interpreter with -I against the untrusted image path.
"""
import argparse, struct, sys

try:
    from unicorn import *
    from unicorn.arm_const import *
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
except ImportError:
    sys.exit("run with the emu venv: .venv-emu/bin/python")

IMAGE_DELTA = 0x0123FFB8          # vaddr = payload_offset + delta
MODULE_VBASE = 0x0193FFB8         # payload 0x700000
PAGE = 0x1000
STACK_VA = 0x70000000
STACK_SZ = 0x00100000
RET_SENTINEL = 0xF0000000         # LR; emulation halts here (top-level return)

# Known slot -> name for annotating calls that land on a per-slot handler.
DISPATCHER = 0x01AC7F50
DRIVE_CONTROLLER = 0x01AED690
DRIVE_THUNKS = {0x01AD0448, 0x01AD0544, 0x01AD0818}


def load_decoded(repo):
    # FWUP0005-payload-xor.bin is the DECODED payload (XOR already removed); it
    # maps as-is, no transform. vaddr = payload_file_offset + IMAGE_DELTA.
    dec = open(repo + "/reverse-engineering/firmware/official/"
               "FWUP0005-payload-xor.bin", "rb").read()
    # integrity: decoded main module must match the carve every finding is written
    # against. mod[:0x40] is zero padding, so check a chunk of real content.
    mod = open(repo + "/reverse-engineering/firmware/official/"
               "module-0x0193ffb8-main-app.bin", "rb").read()
    moff = MODULE_VBASE - IMAGE_DELTA          # 0x700000
    assert dec[moff + 0x1000:moff + 0x1040] == mod[0x1000:0x1040], \
        "image mismatch: payload file != main-module carve"
    return dec


def align_down(x):
    return x & ~(PAGE - 1)


def align_up(x):
    return (x + PAGE - 1) & ~(PAGE - 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--call", type=lambda s: int(s, 0), default=DISPATCHER)
    ap.add_argument("--r0", type=lambda s: int(s, 0), default=22)
    ap.add_argument("--max-insns", type=int, default=300000)
    ap.add_argument("--poke", action="append", default=[],
                    help="ADDR=VALUE[:size] written before the call, e.g. "
                         "0x018bb99c=0x11f:2 (size default 4)")
    ap.add_argument("--patch", action="append", default=[],
                    help="VADDR=HEXBYTES written into the image before running — a "
                         "candidate firmware patch, e.g. 0x01adb588=40480 0eb. Little-"
                         "endian bytes exactly as they sit in the image.")
    ap.add_argument("--trace-depth", type=int, default=0,
                    help="if >0, print every call at or below this nesting depth")
    args = ap.parse_args()

    dec = load_decoded(args.repo)
    img_base = align_down(IMAGE_DELTA)
    img_end = align_up(IMAGE_DELTA + len(dec))
    img_sz = img_end - img_base

    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(img_base, img_sz, UC_PROT_ALL)
    uc.mem_write(IMAGE_DELTA, dec)

    for spec in args.patch:
        lhs, rhs = spec.split("=")
        vaddr = int(lhs, 0)
        raw = bytes.fromhex(rhs.replace(" ", ""))
        old = uc.mem_read(vaddr, len(raw))
        uc.mem_write(vaddr, raw)
        print("# patch 0x%08x: %s -> %s"
              % (vaddr, bytes(old).hex(" "), raw.hex(" ")))
    uc.mem_map(STACK_VA, STACK_SZ, UC_PROT_ALL)
    uc.mem_map(RET_SENTINEL & ~(PAGE - 1), PAGE, UC_PROT_ALL)

    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)

    state = {
        "insns": 0,
        "calls": [],          # (depth, from_va, to_va, note)
        "periph": {},         # page -> count of unmapped accesses
        "depth": 0,
        "stop": None,
        "dispatch_slots": [],
    }
    fn_prologues = set()

    def note_for(to_va):
        if to_va == DRIVE_CONTROLLER:
            return "== DRIVE CONTROLLER 0x01aed690 =="
        if to_va in DRIVE_THUNKS:
            return "drive thunk -> controller"
        if to_va == DISPATCHER:
            return "re-dispatch (reads r0 at call time)"
        return ""

    def hook_code(uc, address, size, _):
        state["insns"] += 1
        if state["insns"] > args.max_insns:
            state["stop"] = "instruction cap (%d)" % args.max_insns
            uc.emu_stop()
            return
        try:
            code = uc.mem_read(address, size)
        except UcError:
            return
        for ins in md.disasm(bytes(code), address):
            m = ins.mnemonic
            if m in ("bl", "blx"):
                # resolve target
                to = None
                op = ins.op_str
                if op.startswith("#"):
                    to = int(op[1:], 0)
                else:
                    # register form: read the register value
                    reg = op.strip()
                    rmap = {"r%d" % i: globals()["UC_ARM_REG_R%d" % i]
                            for i in range(13)}
                    rmap.update(lr=UC_ARM_REG_LR, ip=UC_ARM_REG_IP)
                    if reg in rmap:
                        to = uc.reg_read(rmap[reg]) & ~1
                if to is not None:
                    nt = note_for(to)
                    if to == DISPATCHER:
                        slot = uc.reg_read(UC_ARM_REG_R0)
                        nt = "DISPATCH slot %d%s" % (
                            slot, " == DRVMENU" if slot == 22 else "")
                        state["dispatch_slots"].append(slot)
                    state["calls"].append((state["depth"], address, to, nt))

    def hook_unmapped(uc, access, address, size, value, _):
        pg = address & ~(PAGE - 1)
        state["periph"][pg] = state["periph"].get(pg, 0) + 1
        try:
            uc.mem_map(pg, PAGE, UC_PROT_ALL)
        except UcError:
            pass
        return True   # retry the access against the freshly-mapped zero page

    state["stubbed"] = {}

    def hook_fetch_unmapped(uc, access, address, size, value, _):
        # A fetch into unmapped space below the image base is almost always a call
        # into a ROM/OS helper the firmware update does not contain (draw, task,
        # memory primitives). Stub it: map a `bx lr` page so the call returns at
        # once, and continue — the patchable menu logic in the main module runs on.
        # A fetch at a clearly-bad address (null page) is still a real stop.
        if address < IMAGE_DELTA and address >= 0x1000:
            pg = address & ~(PAGE - 1)
            state["stubbed"][pg] = state["stubbed"].get(pg, 0) + 1
            try:
                uc.mem_map(pg, PAGE, UC_PROT_ALL)
                uc.mem_write(pg, (b"\x1e\xff\x2f\xe1") * (PAGE // 4))  # bx lr
            except UcError:
                pass
            return True
        state["stop"] = ("bad call/jump to unmapped 0x%08x" % address)
        uc.emu_stop()
        return False

    # Log reads from outside the firmware image — RAM globals, event state, MMIO.
    # These are the "input" the UI reads; where they are is what Route B must find.
    img_lo, img_hi = IMAGE_DELTA, IMAGE_DELTA + len(dec)
    state["ram_reads"] = {}        # addr -> (count, pc_of_first)

    def hook_ram_read(uc, access, address, size, value, _):
        if not (img_lo <= address < img_hi) and not (
                STACK_VA <= address < STACK_VA + STACK_SZ):
            if address not in state["ram_reads"]:
                state["ram_reads"][address] = [0, uc.reg_read(UC_ARM_REG_PC)]
            state["ram_reads"][address][0] += 1

    uc.hook_add(UC_HOOK_CODE, hook_code)
    uc.hook_add(UC_HOOK_MEM_READ, hook_ram_read)
    uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED,
                hook_unmapped)
    uc.hook_add(UC_HOOK_MEM_FETCH_UNMAPPED, hook_fetch_unmapped)

    for spec in args.poke:
        lhs, rhs = spec.split("=")
        size = 4
        if ":" in rhs:
            rhs, sz = rhs.split(":")
            size = int(sz)
        addr = int(lhs, 0)
        val = int(rhs, 0)
        pg = addr & ~(PAGE - 1)
        try:
            uc.mem_read(pg, 1)
        except UcError:
            uc.mem_map(pg, PAGE, UC_PROT_ALL)
        uc.mem_write(addr, val.to_bytes(size, "little"))
        print("# poke 0x%08x = 0x%x (%d bytes)" % (addr, val, size))

    uc.reg_write(UC_ARM_REG_SP, STACK_VA + STACK_SZ - 0x40)
    uc.reg_write(UC_ARM_REG_LR, RET_SENTINEL)
    uc.reg_write(UC_ARM_REG_R0, args.r0)
    uc.reg_write(UC_ARM_REG_R1, 0)
    uc.reg_write(UC_ARM_REG_R2, 0)
    uc.reg_write(UC_ARM_REG_R3, 0)

    print("# xt1emu — call 0x%08x with r0=%d" % (args.call, args.r0))
    print("# image mapped 0x%08x..0x%08x (%d MiB), stack 0x%08x"
          % (img_base, img_end, img_sz >> 20, STACK_VA))
    try:
        uc.emu_start(args.call, RET_SENTINEL, count=0)
        if state["stop"] is None:
            state["stop"] = "returned to sentinel (clean top-level return)"
    except UcError as e:
        pc = uc.reg_read(UC_ARM_REG_PC)
        state["stop"] = "UcError %s at pc=0x%08x" % (e, pc)

    # ---- report ----
    print("\n## stop reason: %s" % state["stop"])
    print("## instructions executed: %d" % state["insns"])
    calls = state["calls"]
    print("## calls made: %d" % len(calls))

    # distinct call targets, with annotations, in first-seen order
    seen = {}
    order = []
    for depth, frm, to, nt in calls:
        if to not in seen:
            seen[to] = nt
            order.append(to)
    print("\n## distinct call targets (first-seen order):")
    for to in order[:60]:
        tag = ("  <-- " + seen[to]) if seen[to] else ""
        print("   0x%08x%s" % (to, tag))

    # highlight whether the drive path was reached
    reached = [to for to in order if to == DRIVE_CONTROLLER or to in DRIVE_THUNKS]
    print("\n## drive-path landmarks reached: %s"
          % (", ".join("0x%08x" % x for x in reached) if reached else "NONE"))

    ds = state["dispatch_slots"]
    if ds:
        from collections import Counter
        c = Counter(ds)
        print("\n## slots dispatched via 0x01ac7f50 (count): %s"
              % ", ".join("%d×%d" % (n, s) for s, n in c.most_common()))

    print("\n## peripheral / RAM pages touched (unmapped, zero-filled): %d"
          % len(state["periph"]))
    for pg in sorted(state["periph"])[:30]:
        print("   0x%08x  x%d" % (pg, state["periph"][pg]))

    st = state.get("stubbed", {})
    if st:
        print("\n## external/ROM-helper calls stubbed (bx lr): %d distinct pages"
              % len(st))
        for pg in sorted(st, key=lambda a: -st[a])[:12]:
            print("   ~0x%08x  x%d" % (pg, st[pg]))

    rr = state.get("ram_reads", {})
    if rr:
        print("\n## out-of-image reads (input/state globals: addr x count, first pc):")
        for addr in sorted(rr, key=lambda a: -rr[a][0])[:30]:
            cnt, pc = rr[addr]
            print("   0x%08x  x%-4d  first read at pc 0x%08x" % (addr, cnt, pc))


if __name__ == "__main__":
    main()
