// Delete the program currently being processed from the project.
//
// Why this exists: an import can be made with the wrong loader/decoding (that is how a
// carve of XOR-0xFF payload got imported inverted, producing a program with no analysable
// code). Headless has -deleteProject, which removes the WHOLE project -- not usable on a
// project that holds other work. This removes exactly one program, so the project keeps
// meaning what its README says it holds.
//
// Usage:
//   ghidra-headless <proj-dir> <proj> -process <name> -noanalysis \
//     -scriptPath reverse-engineering/ghidra/scripts \
//     -postScript DeleteProgram.java
//
// Refuses to run unless -delete is passed as a script argument, because a script that
// deletes things should be hard to run by accident.

import ghidra.app.script.GhidraScript;
import ghidra.framework.model.DomainFile;

public class DeleteProgram extends GhidraScript {

	@Override
	public void run() throws Exception {
		boolean confirmed = false;
		for (String a : getScriptArgs()) {
			if ("-delete".equals(a)) {
				confirmed = true;
			}
		}
		if (!confirmed) {
			println("DeleteProgram: refusing without -delete. Nothing removed.");
			return;
		}

		DomainFile f = currentProgram.getDomainFile();
		String name = f.getName();
		println("DeleteProgram: deleting " + f.getPathname());
		f.delete();
		println("DeleteProgram: deleted " + name);
	}
}
