/*
 * Fujifilm X-T1 - firmware 5.52 (FWUP0005.DAT)
 *
 * DRAFT, 2026-11-10. Derived entirely from the official update image. Nothing in
 * this file has been executed on a camera. No CAN_* macro is defined, so the
 * patcher reports "No hacks were tested on this model. Be careful." That is the
 * accurate statement, and it is verified below against the patcher itself.
 *
 * TWO CONVENTIONS IN fujihack/patcher DO NOT SURVIVE THE PORT. Both are recorded
 * here rather than papered over (docs/findings/F049).
 *
 * 1. LOAD DELTA. The patcher treats a FIRM_ address as both "where to write in the
 *    image" and "where the code will run". On the X-T1 those differ by 0x0123FFB8
 *    (F014): vaddr = payload_offset + 0x0123FFB8. Injection still works, because
 *    the write offset *is* the payload offset. But the assembler is invoked with
 *    base = FIRM_ address, so any ABSOLUTE branch or pointer it emits is wrong by
 *    that delta at run time. Injected code must be position independent: b/bl to
 *    LOCAL labels, adr, literal loads of constants. Do not NSTUB-call FIRM_
 *    functions from a stub built against this header.
 *
 * 2. PTP SITE. FujiHack's MEM_PTP_9805 is a run-time RAM address that its own
 *    debugger finds on the camera by brute-force search; it is not a file offset.
 *    On the X-A2 the same number lands on float data in the image, not on a
 *    function prologue, and the X-A2 header defines no FIRM_PTP_9805 - so the
 *    patcher's "direct ptp" path is not enabled there either. No static
 *    equivalent was found for the X-T1 (F049 section 5). FIRM_PTP_9805 and
 *    FIRM_PTP_FINISH are therefore left UNDEFINED on purpose. header.def() is
 *    `eval(cpp.subs(name))`, so a missing macro throws
 *    "ReferenceError: FIRM_RST_WRITE is not defined", node exits 7 and no output
 *    file is written - "we do not know" becomes a refusal instead of a write to
 *    a wrong address. Verified for "photo props quick", "direct ptp" and
 *    "hack loader" (F049 section 4). It does not fail politely: node dumps the
 *    whole Emscripten runtime to stderr first.
 */

#define MODEL_NAME "Fujifilm X-T1"
#define MODEL_CODE "0003100100031002000310040003100500031007000310090003101"
#define FIRM_URL "https://dl.fujifilm-x.com/support/firmware/x-t1-552-9cy17ibx/FWUP0005.DAT"

/* vaddr = payload_offset + MODEL_LOAD_DELTA   (F014, Confirmed) */
#define MODEL_LOAD_DELTA 0x0123FFB8

/*
 * INJECTION SITE - a function that static analysis cannot show anything reaching:
 * no BL, no BLX, no absolute pointer to its entry, and no branch or pointer
 * anywhere inside its body. 228 prologues qualified as unreferenced; 194 of those
 * also sit behind a clean boundary (a preceding `pop {..,pc}`), and this is the
 * largest of them, so it is a whole function rather than the tail of one.
 *
 *   payload 0x009f9244   vaddr 0x01c391fc   size 2588 bytes to its first return
 *   prologue e92d4800 (push {r11,lr}) - passes the patcher's own
 *   checkFuncSignature (it requires ~stored[+2] == 0x2d).
 *
 * MAX is set below the measured size on purpose, so an oversized stub is refused
 * rather than silently overwriting the next function.
 *
 * Overwriting it bets that nothing reaches it through a computed dispatch, which
 * static search cannot exclude (F049 section 3). If that bet is wrong the cost is a
 * broken feature, not a failed boot: it is real code with real callers or none.
 */
#define FIRM_IMG_PROPS     0x009f9244
#define FIRM_IMG_PROPS_MAX 2560

/* The first stub built against this site is xt1-552/stub-delay.S: 24 bytes, no
 * memory writes, assembled and decoded by tools/fw-build-stub.py. F050 records
 * what it can and cannot prove - chiefly that without a printing primitive a
 * stub cannot report back, so boot time is its only channel. */

/*
 * NOT DEFINED, deliberately:
 *
 *   FIRM_RST_WRITE / FIRM_RST_CONFIG1 / FIRM_RST_CONFIG2
 *       screen and text primitives. Every printing hack in the patcher needs them
 *       and none has been identified for this model. A guessed address here means
 *       injecting into arbitrary code - the one thing SAFETY rule 3 forbids. A
 *       stub that prints nothing needs none of them.
 *
 *   FIRM_PTP_9805 / FIRM_PTP_FINISH / MEM_PTP_9805 / MEM_PTP_RETURN
 *       see note 2 above.
 */
