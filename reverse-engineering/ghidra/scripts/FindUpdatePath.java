// Find the firmware-update path in a carve: who references the updater's strings, and
// which instructions touch the container header offsets we care about.
//
// Why this exists: the body refuses our images in seconds, so it computes something over
// the container and compares it. Guessing the formula failed (F053). The alternative is
// to read the code that does the comparison, and the updater names its own input file --
// the literal "A:\FWUP%s.1.DAT" is in the payload. That string anchors the code.
//
// Usage:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath reverse-engineering/ghidra/scripts \
//     -postScript FindUpdatePath.java 0x005fc8fc 0x005fc8f4
//
// Arguments are addresses to look for references TO. Pass the string addresses the carve
// actually contains; in a raw binary loaded at base = payload offset, address == payload
// offset, which is the convention every carve in this repo uses (tools/fw-carve.py).

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;

public class FindUpdatePath extends GhidraScript {

	// Header offsets from the container: 0x208 version2, 0x20C the checked field,
	// 0x210 next, 0x214 the start of the XOR-0xFF payload. A function that reads
	// several of these is parsing the header, and is where the compare lives.
	private static final String[] HEADER = { "0x20c", "0x208", "0x210", "0x214", "0x1f4", "0x218" };

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();

		// A census first, always. A null `(none)` below is only informative if the analyser
		// actually found code here; an inverted or mis-based import prints the same nulls
		// as a genuinely code-free region, and that ambiguity already cost a run.
		int functions = 0;
		int instructions = 0;
		for (ghidra.program.model.listing.Instruction i : currentProgram.getListing()
				.getInstructions(true)) {
			instructions++;
		}
		for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
			functions++;
		}
		println("== census ==");
		println("  program     : " + currentProgram.getName());
		println("  functions   : " + functions);
		println("  instructions: " + instructions);
		println("");

		for (String a : args) {
			Address target = toAddr(Long.parseLong(a.replaceFirst("^0[xX]", ""), 16));
			println("");
			println("== references to " + target + " ==");
			ReferenceIterator refs = currentProgram.getReferenceManager().getReferencesTo(target);
			int n = 0;
			while (refs.hasNext()) {
				Reference r = refs.next();
				Address from = r.getFromAddress();
				Function f = getFunctionContaining(from);
				println(String.format("  from %s  %-18s %s", from, r.getReferenceType(),
						f == null ? "<no function>" : f.getName() + " @" + f.getEntryPoint()));
				n++;
			}
			if (n == 0) {
				println("  (none)");
			}
		}

		println("");
		println("== instructions naming a container header offset ==");
		int shown = 0;
		InstructionIterator it = currentProgram.getListing().getInstructions(true);
		while (it.hasNext()) {
			Instruction ins = it.next();
			String text = ins.toString();
			for (String needle : HEADER) {
				if (text.contains(needle)) {
					Function f = getFunctionContaining(ins.getAddress());
					println(String.format("  %s  %-44s %s", ins.getAddress(), text,
							f == null ? "" : f.getName() + " @" + f.getEntryPoint()));
					shown++;
					break;
				}
			}
		}
		println("total: " + shown);
	}
}
