// List instructions that name any of the given immediate values, with the containing function.
//
// Why this exists: the specific scans in this repo (FindUpdatePath) look for one family of
// constants. Questions arrive as "which code tests bit 7", "who compares against 0x80", "who uses
// 0x4000" -- a generic immediate scan answers all of them without a new script each time.
//
// Usage:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath reverse-engineering/ghidra/scripts \
//     -postScript ScalarScan.java 0x80 0xff 0x4000
//
// Values are matched against the rendered operand text, which is deliberately dumb: it cannot
// miss a constant that Ghidra printed, and the false positives it admits (a stack offset that
// happens to share a number) are visible in the output rather than silently filtered.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class ScalarScan extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length == 0) {
			println("ScalarScan: give at least one hex value");
			return;
		}
		List<String> needles = new ArrayList<>();
		for (String a : args) {
			long v = Long.parseLong(a.replaceFirst("^0[xX]", ""), 16);
			needles.add(String.format("0x%x", v));
		}

		int shown = 0;
		Map<String, Integer> byFunction = new LinkedHashMap<>();
		InstructionIterator it = currentProgram.getListing().getInstructions(true);
		while (it.hasNext()) {
			Instruction ins = it.next();
			String text = ins.toString();
			for (String n : needles) {
				if (text.contains(n)) {
					Function f = getFunctionContaining(ins.getAddress());
					String key = f == null ? "<no function>" : f.getName() + " @" + f.getEntryPoint();
					byFunction.merge(key, 1, Integer::sum);
					if (shown < 60) {
						println(String.format("  %s  %-42s %s", ins.getAddress(), text, key));
					}
					shown++;
					break;
				}
			}
		}
		println("");
		println("total instructions naming " + needles + ": " + shown);
		for (Map.Entry<String, Integer> e : byFunction.entrySet()) {
			println("  " + e.getValue() + "x  " + e.getKey());
		}
	}
}
