# Safety and engineering rules

From the project directive, section 6. These are mandatory and not subject to
convenience.

1. **Stock firmware remains the default.**
2. **No experimental firmware flashing** during initial milestones.
3. **Never write to unidentified camera memory addresses.**
4. **Never connect an ESP32 GPIO directly to unidentified camera electrical contacts.**
5. **Verify voltage levels and electrical characteristics** before hardware interfacing.
6. **Never assume USB configuration properties are writable.**
7. **Never assume Wi-Fi commands support every camera setting.**
8. **Keep original firmware dumps and hashes.**
9. **Document all camera modifications.**
10. **Do not use the physical camera as an uncontrolled test environment.**
11. **Separate confirmed facts from hypotheses.**
12. **Maintain reproducible test procedures.**

## How rule 10 is operationalised in Phase 1

The camera is the one irreplaceable component in this project, and it is already damaged.
Every camera-touching step is a **named experiment** in
[`EXPERIMENTS.md`](EXPERIMENTS.md), approved before it runs, with someone watching the
body while it runs.

Specifically:

- **Read-only by default.** Experiments 1 and 2 write nothing. They can run unattended.
- **Writes are attended.** Experiments 3 and 4 modify camera state and must not run
  without a person watching the camera. The experiment scripts for them are deliberately
  separate from the discovery script so neither can run by accident.
- **Record the starting state before changing it,** and restore it afterwards.
- **No speculative property writes.** Only properties the camera advertises, only values
  from its own accepted-value list. No sweeping a property space to see what happens.
- **No vendor opcode fuzzing.** The Fuji PTP vendor space (`0x90xx` opcodes, `0xDxxx`
  properties) contains undocumented calls including `ResetSetting` (`0xD17F`). Those are
  not to be poked at speculatively on the only camera we have.

## Rule 6, restated because it is the project's main failure mode

A property appearing in `gphoto2 --list-config` means the camera advertised it in its
`DeviceInfo`. That is all it means. It does not mean writable. A write returning success
does not mean honoured. The only acceptable proof that a setting changed is the camera's
own display plus the EXIF of a frame taken afterwards.
