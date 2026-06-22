# Current Task: M38 Ichibangai Capture Feasibility Recon

Active task file: `docs/tasks/M38_Ichibangai_Capture_Feasibility_Recon.md`

## Current phase

M37 added a local live mjai source API for already-normalized mjai events. The
next phase is to investigate whether the Windows PC client for Ichibangai /
Riichi City can be observed locally and eventually bridged into that API.

This task is reconnaissance only. It should determine the client shape,
transport clues, and safest next integration path before any platform adapter
or packet decoder is written.

## Task objective

Perform a local, read-only feasibility check for the installed Windows PC
client at:

```text
E:\RiichicityLauncher
```

The output should identify the application/runtime shape, observable network
metadata, plausible capture direction, and requirements for the next milestone.

## In scope

* Inspect local installation files and directory structure.
* Inspect running process names, paths, command lines, and loaded metadata.
* Inspect local TCP connection metadata for the client process.
* Compare findings with the existing Akagi capture architecture at a conceptual
  level.
* Produce a written feasibility report in the active task file.
* Keep all commands read-only.

## Out of scope

Do not implement:

* live capture code;
* Ichibangai / Riichi City platform adapter code;
* packet payload capture or packet dumps;
* TLS interception, CA installation, or certificate trust changes;
* decryption, anti-cheat bypass, or process injection;
* protocol decoding;
* autoplay or command injection;
* ranked-match assistance;
* copying Akagi source code;
* scoring
* yaku validation;
* polished production UI;
* training question generation;
* gameplay mistake detection;
* discard quality judgment.

## Expected modified files

```text
docs/CURRENT_TASK.md
docs/tasks/M38_Ichibangai_Capture_Feasibility_Recon.md
```

## Validation commands

No code changes are expected for this task. If code is changed unexpectedly,
run the affected backend or frontend tests before closing the task.
