# PROJECT DIRECTIVE — FUJIFILM X-T1 REVIVAL

**Project codename:** XT1 Revival
**Version:** 0.1 — Initial Engineering Directive
**Target hardware:** Fujifilm X-T1
**Target firmware:** X-T1 firmware 5.52 (verify actual installed version)
**Host environment:** Pop!\_OS / Linux
**Primary controller:** ESP32 with OLED and rotary encoders
**Initial camera firmware policy:** Stock firmware only

***

# 1. PROJECT MISSION

Develop an open-source hardware and software ecosystem to restore and extend the usability of a Fujifilm X-T1 whose upper-left physical control assembly has become unusable.

The camera has a physically damaged conductive layer / flex circuit affecting the left-side controls, including:

* ISO selection.
* DRIVE mode selection.
* Other controls associated with the affected assembly.

The shutter button has already been physically repaired.

Replacing the complete upper camera assembly is economically unattractive. The objective is to investigate whether the camera can be operated through alternative electronic interfaces without replacing the damaged assembly.

The project has two parallel research directions:

**A. External control replacement**

Develop a programmable ESP32-based accessory that communicates with the X-T1 through USB or Wi-Fi and replaces the functionality of damaged physical controls.

**B. Firmware reverse engineering**

Investigate the X-T1 firmware, internal settings architecture and control mappings to identify opportunities for future custom firmware, additional controls and expanded photographic functionality.

The project must deliver practical functionality using the original camera firmware before attempting custom firmware installation.

# 2. CORE OBJECTIVES

Priority order:

1. Restore ISO control.
2. Restore DRIVE mode control.
3. Establish reliable camera-state reading and verification.
4. Build a physical external controller.
5. Expand control to other camera settings.
6. Develop a reusable film-recipe management system.
7. Investigate custom firmware and image-processing possibilities.
8. Publish reusable documentation and open-source tooling.

Do not prioritize speculative custom firmware features over restoring basic camera functionality.

# 3. TECHNICAL ARCHITECTURE

## 3.1 Hardware

Target controller:

* ESP32 development board, preferably ESP32-S3.
* Small monochrome OLED, preferably SSD1306 128×64.
* Two rotary encoders with push buttons.
* Three additional tactile buttons.
* USB power initially.
* Custom 3D-printed enclosure.

Initial control assignment:

* Encoder 1: ISO.
* Encoder 2: DRIVE.
* Encoder 1 press: ISO mode / selection.
* Encoder 2 press: confirm DRIVE selection.
* Additional buttons: menu, back and configurable shortcut.

These assignments are provisional and can change as the interface develops.

Important: verify USB host/OTG capabilities of the selected ESP32-S3 board. USB-C connectivity alone does not guarantee USB host functionality.

## 3.2 Communication architecture

Investigate two independent communication backends.

**USB backend**

* USB PTP.
* libgphoto2.
* Camera configuration properties.
* Read/write capabilities.
* USB protocol inspection.

**Wi-Fi backend**

* Fujifilm Camera Remote protocol.
* Camera discovery.
* Command identification.
* State retrieval.
* Remote setting modification.

Do not assume all settings are writable through either interface.

## 3.3 Software architecture

Keep the controller interface independent of the communication protocol.

Suggested abstraction:

```
CameraBackend
    connect()
    disconnect()
    get_camera_state()
    get_iso()
    set_iso(value)
    get_drive_mode()
    set_drive_mode(value)
    get_white_balance()
    set_white_balance(value)
    get_film_simulation()
    set_film_simulation(value)
```

Implement separate backends:

```
USBPTPBackend
WiFiBackend
```

The ESP32 should eventually communicate through a documented command interface rather than implementing camera-specific protocol logic directly in the UI.

A Linux/Python host bridge is acceptable for the first prototype.

# 4. AGENT ORGANIZATION

The orchestrator should delegate work to specialized agents.

## AGENT 01 — PROJECT COORDINATOR / SYSTEM ARCHITECT

Responsibilities:

* Maintain project roadmap.
* Coordinate agent dependencies.
* Review technical findings.
* Maintain shared documentation.
* Prevent duplicated research.
* Validate milestones.
* Maintain issue and decision logs.

Deliverables:

* Architecture documentation.
* Project task board.
* Technical decision records.
* Integration reports.

## AGENT 02 — USB / PTP RESEARCH ENGINEER

Primary objective: establish whether the X-T1 can be controlled through USB using its original firmware.

Research:

* X-T1 USB communication.
* PTP implementation.
* libgphoto2 support.
* Camera configuration properties.
* Readable and writable settings.
* Accepted ISO and DRIVE values.
* Camera-state synchronization.

Initial tools:

* Python 3.
* gphoto2.
* libgphoto2.
* usbutils.
* Wireshark.
* USB packet inspection tools.

Required experiments:

1. Detect camera over USB.
2. Retrieve camera information.
3. Enumerate configuration properties.
4. Read ISO.
5. Attempt ISO modification if supported.
6. Verify the setting on-camera.
7. Investigate DRIVE mode.
8. Document unsupported or inaccessible properties.

Deliverable:
A capability matrix documenting each property, read/write status, accepted values and verification method.

Do not claim a setting is controllable merely because it appears in the configuration listing.

## AGENT 03 — WI-FI / PROTOCOL RESEARCH ENGINEER

Primary objective: investigate the Fujifilm Camera Remote protocol.

Research:

* Camera Wi-Fi connection.
* Device discovery.
* Communication protocol.
* Remote shooting commands.
* ISO modification.
* DRIVE modification.
* State retrieval.
* Protocol differences between remote shooting and ordinary camera operation.

Investigate whether communication can be reproduced using Python.

Required deliverables:

* Protocol documentation.
* Captured and annotated traffic.
* Reproducible command experiments.
* Python proof of concept.
* List of supported and unsupported settings.

Do not assume that the official application exposes every internal camera setting.

## AGENT 04 — ESP32 EMBEDDED ENGINEER

Primary objective: build the physical controller.

Technology:

* ESP-IDF.
* C/C++.
* SSD1306 OLED.
* Rotary encoder drivers.
* Button debouncing.
* Command queue.
* Connection management.

Develop in stages:

1. OLED interface.
2. Encoder input.
3. Button navigation.
4. Mock camera backend.
5. Communication with Linux host.
6. Integration with USB or Wi-Fi backend.
7. Camera-state feedback.

The controller must never display a setting as successfully changed until the camera confirms it.

## AGENT 05 — FIRMWARE REVERSE ENGINEERING ENGINEER

Primary objective: investigate the X-T1 firmware without modifying the physical camera.

Research:

* Firmware 5.52.
* Firmware image extraction.
* Architecture and processor identification.
* Firmware filesystem and executable structure.
* Physical input mapping.
* Settings storage and state representation.
* Existing FujiMod research.
* Existing FujiHack research.

Tools:

* Ghidra.
* Python.
* Binary inspection utilities.
* Firmware extraction tools.
* Git.

Research references:

* [https://www.fujimod.com/](https://www.fujimod.com/)
* [https://github.com/justjake/fujimod](https://github.com/justjake/fujimod)
* [https://github.com/fujihack/fujihack](https://github.com/fujihack/fujihack)

Required deliverables:

* Firmware structure report.
* Reproducible extraction procedure.
* Relevant function and memory mapping notes.
* Physical input architecture documentation.
* Assessment of possible custom input remapping.

Initial scope is static analysis and documentation only.

No experimental firmware flashing.

## AGENT 06 — DOCUMENTATION / TEST ENGINEER

Responsibilities:

* Maintain hardware compatibility matrix.
* Document experiments.
* Record reproducible procedures.
* Maintain known limitations.
* Review protocol claims.
* Maintain regression tests.

Every technical finding must distinguish:

* Confirmed.
* Experimentally observed.
* Inferred.
* Unknown.
* Disproved.

# 5. DEVELOPMENT MILESTONES

## MILESTONE 00 — PROJECT INITIALIZATION

Tasks:

* Create Git repository.
* Establish directory structure.
* Create issue tracker.
* Define agent responsibilities.
* Establish documentation conventions.
* Record camera firmware version.
* Record hardware and OS information.

Acceptance criteria:

* All agents have access to project documentation.
* Technical findings have a common format.
* Project risks and dependencies are documented.

## MILESTONE 01 — CAMERA COMMUNICATION DISCOVERY

Highest priority.

Tasks:

* Install gphoto2 and libgphoto2.
* Detect X-T1 over USB.
* Enumerate configuration properties.
* Investigate ISO.
* Investigate DRIVE.
* Test remote configuration.
* Verify changes physically.

Parallel:

* Investigate Camera Remote Wi-Fi communication.

Acceptance criteria:

* At least one camera setting can be modified programmatically, or a documented explanation of why the attempted interfaces cannot do so.
* Camera state can be read and verified.
* All tests are reproducible.

## MILESTONE 02 — PYTHON CONTROL BRIDGE

Develop a Linux/Python application.

Requirements:

* Camera connection management.
* Camera property enumeration.
* ISO read/write where supported.
* DRIVE read/write where supported.
* Camera-state reporting.
* Error handling.
* Command logging.

Acceptance criteria:

* Reliable operation across repeated commands.
* No false success reporting.
* Camera reconnection is handled safely.

## MILESTONE 03 — ESP32 PROTOTYPE

Tasks:

* Select compatible ESP32-S3 board.
* Implement OLED interface.
* Implement rotary encoders.
* Implement menu navigation.
* Establish communication with Python bridge.
* Implement mock camera mode.

Acceptance criteria:

* Fully functional interface with simulated camera data.
* Correct encoder operation.
* Reliable command transmission.
* Clear connection and error status.

## MILESTONE 04 — CAMERA INTEGRATION

Tasks:

* Integrate actual camera backend.
* Implement ISO control.
* Implement DRIVE control if supported.
* Implement state synchronization.
* Add connection recovery.

Acceptance criteria:

* At least one damaged physical control function is replaced.
* Controller reliably reads back actual camera settings.
* No modification to original firmware.

## MILESTONE 05 — EXTENDED CONTROL

Investigate:

* Shutter speed.
* Exposure compensation.
* White balance.
* Film simulation.
* Dynamic range.
* Other available settings.

Only implement properties confirmed to be supported by the camera.

## MILESTONE 06 — FILM RECIPE MANAGEMENT

Develop a structured recipe format.

Example:

```
{
  "name": "Example Recipe",
  "camera": "Fujifilm X-T1",
  "film_simulation": "Classic Chrome",
  "highlight": 1,
  "shadow": 1,
  "color": 2,
  "sharpness": 0,
  "noise_reduction": -2,
  "white_balance": "Auto"
}
```

This is an illustrative schema. Validate actual accepted values and parameter availability.

Features:

* Recipe database.
* Recipe selection.
* Parameter validation.
* Apply recipe to camera.
* Read back applied settings.
* Import/export JSON.
* User-created recipes.

## MILESTONE 07 — CUSTOM FIRMWARE RESEARCH

Investigate:

* Alternative input mappings.
* Firmware settings architecture.
* Additional menu controls.
* JPEG processing pipeline.
* Custom film rendering possibilities.
* Firmware modification and recovery requirements.

Do not proceed to firmware flashing without a proven recovery strategy.

# 6. SAFETY AND ENGINEERING RULES

These rules are mandatory.

1. Stock firmware remains the default.
2. No experimental firmware flashing during initial milestones.
3. Never write to unidentified camera memory addresses.
4. Never connect an ESP32 GPIO directly to unidentified camera electrical contacts.
5. Verify voltage levels and electrical characteristics before hardware interfacing.
6. Never assume USB configuration properties are writable.
7. Never assume Wi-Fi commands support every camera setting.
8. Keep original firmware dumps and hashes.
9. Document all camera modifications.
10. Do not use the physical camera as an uncontrolled test environment.
11. Separate confirmed facts from hypotheses.
12. Maintain reproducible test procedures.

# 7. REPOSITORY STRUCTURE

```
xt1-revival/
├── README.md
├── PROJECT_DIRECTIVE.md
├── ROADMAP.md
├── TASKS.md
├── DECISIONS.md
├── hardware/
│   ├── components/
│   ├── schematics/
│   ├── pcb/
│   └── enclosure/
├── esp32/
│   ├── firmware/
│   ├── drivers/
│   └── ui/
├── host/
│   └── python/
├── protocol/
│   ├── usb-ptp/
│   ├── wifi/
│   └── captures/
├── reverse-engineering/
│   ├── firmware/
│   ├── ghidra/
│   └── reports/
├── recipes/
├── tests/
└── docs/
```

# 8. AGENT REPORTING FORMAT

Every agent must report:

**Task:**
What was investigated?

**Hypothesis:**
What did we expect?

**Method:**
What tools and experiments were used?

**Results:**
What actually happened?

**Evidence:**
Logs, screenshots, source code, packet captures or references.

**Confidence:**
Confirmed / Observed / Inferred / Unknown / Disproved.

**Limitations:**
What remains unresolved?

**Next action:**
What should happen next?

Do not accept undocumented conclusions.

# 9. INITIAL ORCHESTRATOR INSTRUCTIONS

Start with MILESTONE 00 and MILESTONE 01.

Delegate USB and Wi-Fi research in parallel.

Start firmware research as a separate, read-only workstream.

The embedded engineer can develop the OLED and encoder interface using mock camera data while the communication engineers investigate the camera.

Do not purchase hardware until the component requirements are confirmed.

Do not begin full integration until the communication interface is understood.

The coordinator must produce a consolidated report identifying:

* Which camera settings can be read.
* Which camera settings can be modified.
* Which protocol is most suitable.
* Which ESP32 architecture is appropriate.
* What remains technically uncertain.

**Immediate objective: prove that the dead ISO and DRIVE controls can be replaced through an external electronic interface while preserving the original Fujifilm X-T1 firmware.**

# 10. LONG-TERM VISION

XT1 Revival should eventually become a reusable open-source platform for extending the life and functionality of older Fujifilm cameras.

Potential future directions:

* Programmable external controls.
* Custom shooting interfaces.
* Community film recipe management.
* Remote configuration.
* Custom firmware.
* Experimental JPEG processing.
* Alternative control layouts.
* Support for additional Fujifilm camera generations.

Build the smallest reliable solution first. Keep the architecture modular enough to support these future developments.
