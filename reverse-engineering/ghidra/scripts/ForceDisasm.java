// Force disassembly at given addresses, then report what landed.
//
// WHY THIS IS SEPARATE FROM DumpDisasm
// ------------------------------------
// DumpDisasm is read-only: it reports what the analyser already decided. This
// script CHANGES the Ghidra database by asserting "there is code here". That is
// an analyst's claim, not an observation, and mixing the two in one tool makes
// it impossible to tell afterwards which addresses Ghidra found on its own and
// which ones we insisted on. Keeping them apart keeps that distinction in the
// artifact.
//
// Nothing here touches the camera. The only thing written is our own analysis
// database (D029 bars camera writes, not analysis).
//
// Run:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath <this dir> -postScript ForceDisasm.java 0x80000000 [0xaddr ...]
//
// @category XT1

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Instruction;

public class ForceDisasm extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 1) {
			println("ForceDisasm: refusing to run without at least one address");
			return;
		}
		for (String a : args) {
			Address addr = currentProgram.getAddressFactory().getDefaultAddressSpace()
				.getAddress(Long.parseLong(a.replaceFirst("^0[xX]", ""), 16));
			boolean ok = disassemble(addr);
			Instruction ins = currentProgram.getListing().getInstructionAt(addr);
			println(String.format("ForceDisasm: %s disassemble=%s -> %s",
				addr, ok, ins == null ? "(still nothing)" : ins.toString()));
		}
	}
}
