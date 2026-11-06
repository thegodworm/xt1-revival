// Dump a disassembly window plus an analysis census, as plain text.
//
// WHY THIS EXISTS
// ---------------
// Ghidra's own output is a GUI. Findings in this project have to be auditable
// from the repo, so every address quoted in a finding needs a text artifact
// behind it that someone else can regenerate. This script generates it.
//
// WHY JAVA AND NOT PYTHON
// -----------------------
// Ghidra 12.2 ships PyGhidra but NOT Jython, and PyGhidra needs a pip install of
// the pyghidra/jpype libraries before `-postScript foo.py` will run at all --
// headless fails with "Ghidra was not started with PyGhidra". A .java script is
// compiled by Ghidra on the fly with zero extra dependencies, so it works on a
// stock /opt install. Checked, not assumed: the .py version of this script was
// written first and rejected by headless.
//
// WHAT IT DELIBERATELY DOES NOT DO
// --------------------------------
// It does not interpret. It prints instructions, counts and reference targets.
// Naming what a function *is* happens in a finding, where a confidence label
// gets attached to it (docs/CONVENTIONS.md).
//
// ADDRESS CONVENTION
// ------------------
// Addresses printed here are Ghidra addresses, which equal
// (load base + file offset) for the image as imported. For a carve from
// tools/fw-carve.py the base is the payload offset, so Ghidra address ==
// payload file offset -- a traceability convention, NOT a claim about the
// firmware's real virtual base (see that tool's header). For the boot ROM the
// base 0x80000000 IS a real address: it is where the jig interface read it from
// and where fffw's `bootrom` command looks for it.
//
// Run:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath <this dir> -postScript DumpDisasm.java <outfile> [startHex] [count]
//
// @category XT1

import java.io.File;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.Reference;

public class DumpDisasm extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 1) {
			println("DumpDisasm: refusing to run without an output path");
			return;
		}
		String outPath = args[0];
		Address start = (args.length > 1)
			? currentProgram.getAddressFactory().getDefaultAddressSpace()
				.getAddress(Long.parseLong(args[1].replaceFirst("^0[xX]", ""), 16))
			: currentProgram.getMinAddress();
		int count = (args.length > 2) ? Integer.parseInt(args[2]) : 64;

		Listing listing = currentProgram.getListing();
		List<String> out = new ArrayList<>();

		out.add("program       : " + currentProgram.getName());
		out.add("language      : " + currentProgram.getLanguageID());
		out.add("compiler spec : " + currentProgram.getCompilerSpec().getCompilerSpecID());
		out.add("image base    : " + currentProgram.getImageBase());
		out.add("exec format   : " + currentProgram.getExecutableFormat());
		out.add("sha256        : " + currentProgram.getExecutableSHA256());
		out.add("");

		out.add("== memory blocks ==");
		for (MemoryBlock b : currentProgram.getMemory().getBlocks()) {
			out.add(String.format("  %-16s %s - %s  %8d bytes  %s%s%s",
				b.getName(), b.getStart(), b.getEnd(), b.getSize(),
				b.isRead() ? "r" : "-", b.isWrite() ? "w" : "-",
				b.isExecute() ? "x" : "-"));
		}
		out.add("");

		long insTotal = 0;
		for (Instruction i : listing.getInstructions(true)) {
			insTotal++;
		}
		List<Function> funcs = new ArrayList<>();
		for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
			funcs.add(f);
		}

		out.add("== census ==");
		out.add("  instructions : " + insTotal);
		out.add("  functions    : " + funcs.size());
		out.add("");

		out.add("== functions ==");
		for (Function f : funcs) {
			out.add(String.format("  %s  %-30s %6d bytes",
				f.getEntryPoint(), f.getName(), f.getBody().getNumAddresses()));
		}
		out.add("");

		out.add(String.format("== disassembly from %s (%d instructions) ==", start, count));
		Instruction ins = listing.getInstructionAt(start);
		if (ins == null) {
			ins = listing.getInstructionAfter(start);
			if (ins != null) {
				out.add("  (nothing disassembled exactly at " + start
					+ "; first instruction after is " + ins.getAddress() + ")");
			}
		}
		int n = 0;
		while (ins != null && n < count) {
			Address a = ins.getAddress();
			StringBuilder bs = new StringBuilder();
			for (byte b : ins.getBytes()) {
				bs.append(String.format("%02x", b & 0xff));
			}
			String tgt = "";
			for (Reference r : ins.getReferencesFrom()) {
				if (!r.getReferenceType().isData() || r.getReferenceType().isIndirect()) {
					tgt = "   -> " + r.getToAddress();
					break;
				}
			}
			// A comment Ghidra itself attached (e.g. a resolved pointer value) is
			// worth carrying through: it is the analyser's own note, not ours.
			String cmt = listing.getComment(CodeUnit.EOL_COMMENT, a);
			if (cmt != null) {
				tgt = tgt + "   ; " + cmt.replace('\n', ' ');
			}
			out.add(String.format("  %s  %-8s  %s%s", a, bs, ins.toString(), tgt));
			ins = listing.getInstructionAfter(a);
			n++;
		}

		StringBuilder sb = new StringBuilder();
		for (String l : out) {
			sb.append(l).append('\n');
		}

		File f = new File(outPath);
		if (f.getParentFile() != null) {
			f.getParentFile().mkdirs();
		}
		try (PrintWriter pw = new PrintWriter(f)) {
			pw.print(sb);
		}
		println("DumpDisasm: wrote " + out.size() + " lines to " + outPath);
	}
}
