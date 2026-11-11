// List every reference whose TARGET lies inside a range, grouped by the containing function.
//
// Why this exists: FindUpdatePath can only look up references to one address at a time, which is
// useless for a question shaped like "who reads anything in this 196 KB data table". The message
// table's records are addressed by offset somewhere; the cheapest way to find the renderer is to
// ask which code points into that span at all, then look at the functions that do.
//
// Usage:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath reverse-engineering/ghidra/scripts \
//     -postScript RangeRefs.java 0x5f0000 0x620000
//
// Addresses are Ghidra addresses. For a carve loaded at base = payload offset, those equal payload
// offsets; for the main-app module loaded at its real base, they are virtual addresses.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;

import java.util.LinkedHashMap;
import java.util.Map;

public class RangeRefs extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 2) {
			println("RangeRefs: need LO and HI in hex");
			return;
		}
		long lo = Long.parseLong(args[0].replaceFirst("^0[xX]", ""), 16);
		long hi = Long.parseLong(args[1].replaceFirst("^0[xX]", ""), 16);

		ReferenceIterator it = currentProgram.getReferenceManager()
				.getReferenceIterator(currentProgram.getMemory());
		int total = 0;
		Map<String, Integer> byFunction = new LinkedHashMap<>();
		while (it.hasNext()) {
			Reference r = it.next();
			Address to = r.getToAddress();
			if (to == null || !to.isMemoryAddress()) {
				continue;
			}
			long v = to.getOffset();
			if (v < lo || v > hi) {
				continue;
			}
			total++;
			Function f = getFunctionContaining(r.getFromAddress());
			String key = f == null ? "<no function> @" + r.getFromAddress()
					: f.getName() + " @" + f.getEntryPoint();
			byFunction.merge(key, 1, Integer::sum);
			if (total <= 40) {
				println(String.format("  %s -> %s  (%s)  in %s", r.getFromAddress(), to,
						r.getReferenceType(), key));
			}
		}
		println("");
		println("total references into 0x" + Long.toHexString(lo) + "..0x"
				+ Long.toHexString(hi) + ": " + total);
		for (Map.Entry<String, Integer> e : byFunction.entrySet()) {
			println("  " + e.getValue() + "x  " + e.getKey());
		}
	}
}
