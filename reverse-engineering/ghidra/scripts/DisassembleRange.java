// Disassemble a range and follow flow, so a fresh raw-binary import can be read.
//
// WHY THIS EXISTS
// ---------------
// `DumpDisasm` reports what the analyser decided; on a raw carve with no entry point the
// analyser decides nothing, so the window comes back empty (measured: 17 lines, zero
// instructions, on a 128 KiB carve whose target address was correct). `ForceDisasm` asserts ONE
// address, which is not enough to read a function.
//
// This script is the same kind of claim as ForceDisasm -- "there is code here" -- made over a
// window and then followed along control flow. It is deliberately NOT folded into ForceDisasm:
// the single-address version is what a finding cites when it says an address is an instruction,
// and changing that contract would make old artifacts unreproducible.
//
// ADDRESSING
// ----------
// For a carve from tools/fw-carve.py loaded at base = payload offset, addresses here equal
// payload offsets. That is the repo's traceability convention, not a claim about a virtual base.
// For an image where the real base is known (the main module, 0x0123ffb8 delta) load at the real
// base instead and quote virtual addresses.
//
// THUMB: pass `thumb` as a third argument.
//
// This image is MIXED ISA, and that was measured rather than assumed. Counting 16-bit `push
// {..,lr}` (0xB5xx) against 32-bit `push {..,lr}` (0xE92Dxxxx) per 128 KiB:
//
//   0x180000   69 Thumb vs   2 ARM      0x500000   81 vs  17
//   0x1c0000   97 vs 13                 0xa80000  495 vs 151   (sqlite)
//   0x700000   10 vs 231   (main app)   0xa00000   19 vs 736
//
// So the WiFi stack is Thumb and the main application is ARM. An ARM-only disassembly of a Thumb
// function prints a few plausible instructions followed by nonsense, which is exactly what
// happened at 0x189f64 before this flag existed. The mode is chosen by that census, and every
// address quoted from a Thumb dump should say so.
//
// Run:
//   ghidra-headless <proj-dir> <proj> -import <carve> -processor ARM:LE:32:v5t \
//     -loader BinaryLoader -loader-baseAddr <base> -noanalysis \
//     -scriptPath <this dir> \
//     -postScript DisassembleRange.java 0x189f64 0x18a190 [thumb] \
//     -postScript DumpDisasm.java /tmp/out.asm 0x189f64 140
//
// @category XT1

import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.Instruction;

import java.math.BigInteger;

public class DisassembleRange extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 2) {
			println("DisassembleRange: need START and END in hex");
			return;
		}
		Address start = currentProgram.getAddressFactory().getDefaultAddressSpace()
				.getAddress(Long.parseLong(args[0].replaceFirst("^0[xX]", ""), 16));
		Address end = currentProgram.getAddressFactory().getDefaultAddressSpace()
				.getAddress(Long.parseLong(args[1].replaceFirst("^0[xX]", ""), 16));        AddressSet set = new AddressSet(start, end);

		// The TMode context register is what tells Ghidra's ARM language to decode Thumb. Set it
		// over the range BEFORE disassembling, or the same bytes decode as 32-bit ARM and produce
		// the mixture of plausible-then-nonsense instructions that misled the 0x189f64 attempt.
		boolean thumb = args.length > 2 && args[2].equalsIgnoreCase("thumb");
		if (thumb) {
			Register tmode = currentProgram.getProgramContext().getRegister("TMode");
			if (tmode == null) {
				println("DisassembleRange: no TMode register in this language; cannot select Thumb");
				return;
			}
			currentProgram.getProgramContext().setValue(tmode, start, end, BigInteger.ONE);
		}

		DisassembleCommand cmd = new DisassembleCommand(set, null, true);
		boolean applied = cmd.applyTo(currentProgram, monitor);

		int n = 0;
		for (Instruction i : currentProgram.getListing().getInstructions(set, true)) {
			n++;
		}        println(String.format("DisassembleRange: %s..%s mode=%s applied=%s instructions=%d",
				start, end, thumb ? "thumb" : "arm", applied, n));
	}
}
