@ X-T1 5.52 -- first injectable stub: a timing probe at FIRM_IMG_PROPS.
@
@ This is deliberately the most boring thing that can be put at 0x009f9244. It
@ answers one question and risks almost nothing: does anything reach this
@ address, and if so does the body survive a foreign function there?
@
@ POSITION INDEPENDENCE. The patcher assembles this at base = FIRM_IMG_PROPS
@ (0x009f9244) but the code runs at payload_offset + 0x0123FFB8 (F049 section 3),
@ so any absolute branch or address it emitted would be wrong by that delta at
@ run time. Every instruction below is immediate or PC-relative: push/pop, movw,
@ movt, subs, and a local branch. Nothing encodes an address, so the delta
@ cancels. tools/fw-build-stub.py refuses to emit bytes if any instruction falls
@ outside that set, and it fails if the object needs a relocation.
@
@ WHAT IT DOES: ~134 M cycles of arithmetic, then returns. It touches no memory
@ at all -- no load, no store, no literal pool -- so it cannot fault on an
@ unmapped or read-only address, which is the failure mode a first stub must not
@ have. r4 is saved and restored, LR is preserved, SP stays 8-byte aligned
@ (AAPCS), and it returns to its caller rather than falling through.
@
@ WHAT IT PROVES: if something reaches this address during boot, power-on to
@ first activity is measurably slower than stock -- see the table in
@ docs/findings/F050. If nothing reaches it, timing and behaviour are identical
@ to stock, which is the expected outcome for a function that no static
@ reference reaches (F049 section 2). Either way the image proves installation:
@ 24 bytes differ at payload 0x009f9244 and nowhere else.
@
@ WHAT IT CANNOT DO: print, count, or report. Every printing primitive on this
@ model is undefined on purpose (xt1_552.h), so a stub that "reports back" would
@ need an address we do not have. Timing is the only channel that costs nothing.
@
@ TUNING. DELAY is the two lines `movw`/`movt` below, and 0x02000000 is a
@ deliberate middle: long enough that one call is visible on a stopwatch, short
@ enough that a handful of calls is survivable. An in-order ARM core spends about
@ four cycles per iteration (subs plus a taken bne), so 0.34 s at 400 MHz,
@ 0.67 s at 200 MHz, 1.3 s at 100 MHz. If the body takes tens of seconds to come
@ up, the site is hot; pull the battery and reflash the 5.55 rollback image.

	.arm
	.text
	.global xt1_probe
xt1_probe:
	push	{r4, lr}		@ 8 bytes: SP remains 8-byte aligned
	movw	r4, #0			@ \
	movt	r4, #0x0200		@ / r4 = 0x02000000 iterations
1:
	subs	r4, r4, #1
	bne	1b
	pop	{r4, pc}		@ restore r4, return through LR
