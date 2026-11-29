# Manufacturing

Use `hw/remake.kicad_pro` with **KiCad 10.0.7 or newer**. Manufacture two separate,
identical, **two-layer** half PCBs; do not mirror a second layout or panelize them.
The current board/model stack assumes **1.6 mm PCB thickness**.

## Before ordering

- Resolve the findings in the [project checks](../README.md#checks), run the full
  regression suite, and complete the component/physical checks in [assembly](assembly.md).
- Run ERC and refilled DRC with `--exit-code-violations`; DRC also needs
  `--refill-zones --schematic-parity`. Do not waive findings for a release.
- Preserve the current rules: 0.3048 mm signal / 0.6096 mm Power tracks,
  0.2032 mm class clearance, 0.60/0.30 mm via diameter/drill, 0.25 mm minimum
  hole clearance and 0.5 mm copper-edge clearance. Keep both GND pours, thermals,
  antenna keepout and solder-selection gaps intact.
- Refill **and save** the checked PCB before exporting. Inspect both faces,
  Gerbers and drills in a CAM viewer and verify the fabricator's interpretation.
  CAD checks alone do not approve the battery, stack, keycap fit or RF performance.

## Fabrication archive

**Upload only `remake-jlcpcb.zip` to JLCPCB.** It contains exactly one design's
Gerbers and drills—not separate left/right designs or presentation files.
Select the quantity needed for two identical halves per keyboard.

The flat archive contains:

| Layers/files | Extensions |
|---|---|
| Front/back copper | `.gtl`, `.gbl` |
| Front/back solder mask | `.gts`, `.gbs` |
| Front/back silkscreen | `.gto`, `.gbo` |
| Front/back solder paste | `.gtp`, `.gbp` |
| Board outline | `.gm1` |
| Separate plated/non-plated drills | `remake-PTH.drl`, `remake-NPTH.drl` |

Use Protel Gerber extensions, X2 metadata, millimetres, 4.6 Gerber coordinates
and absolute-origin decimal Excellon drills. Paste is included for stencils;
this is not a PCB-assembly package with a BOM and placement file.

### Local production builds

From the repository root, generate the complete production-file bundle with:

```sh
make production
# Keep an independent one-off build:
make production OUTPUT=build/one-off
# Print the revision without building:
make revision
```

`OUTPUT` defaults to `build/release` and must not already exist. The build derives
`REVISION` once from `git describe --tags --dirty`, removing only an initial `v`.
Missing Git tags/history are fatal rather than silently using the project's
stored revision. Git's `-dirty` suffix covers tracked changes, not untracked
files; commit new design dependencies for reproducible builds. Release CI fetches
full history/tags and uses `REQUIRE_CLEAN=1`, rejecting tracked and untracked changes.

The build stages the KiCad project, local libraries and approved component
models. It stamps the project text variable and PCB property, runs gated ERC
and refilled/saved DRC with schematic parity, and exports that same checked PCB.
It preserves the source label positions and font sizes; an overlong revision
that clips the silkscreen fails DRC rather than being truncated or shrunk.
It then creates the one-design fabrication ZIP, schematic PDF, left/right
assembly PNG/STEP previews, coverage notes, compatible Case v1.0 body STEP files
and `SHA256SUMS`. Case revision numbers remain independent of PCB revisions.

Git, Make, KiCad CLI/`pcbnew` and FreeCAD Python modules must be available.
The Makefile defaults `PYTHONPATH` to `/usr/lib/freecad/lib` and exports it to
build commands, so a system FreeCAD installation on this machine needs only:

```sh
make production
```

An existing environment value or Make command-line assignment overrides that
default. For the extracted official AppImage:

```sh
PYTHONPATH=/path/to/squashfs-root/usr/lib make production \
  FREECAD_PYTHON="/path/to/squashfs-root/AppRun python"
```

`PYTHON` selects the Python command with KiCad's `pcbnew` module;
`FREECAD_PYTHON` selects the separate FreeCAD-capable Python command. Release CI
uses the same Make target, supplying already validated and round-tripped case
artifacts with `CASE_EXPORT_DIR=build/cases`. Only compatible Case v1.0 files
are included. For local builds, omit that option to export and validate cases
from the current CAD sources. Reports remain in `OUTPUT`'s sibling `kicad/`
directory, even on a failed check; no partial final bundle is published and
neither KiCad nor FreeCAD sources are saved.

### Individual export helpers

To generate only design previews and package an already-generated Gerber directory:

```sh
python3 scripts/export-release.py build/release
python3 scripts/package-jlcpcb.py build/jlcpcb build/release/remake-jlcpcb.zip
```

The preview directory must not already exist; the fabrication ZIP must not
already exist. The packager rejects missing, empty or symlinked required files
and excludes all previews, reports, drill maps and additional designs. It checks
the file set, **not manufacturability or CI status**. Outputs stay in ignored `build/`.

## Releases

Pushing a tag runs the required CI on that commit. Only successful CI and
fabrication packaging permit a checksum-verified **draft** release. Publication
is manual; failed, cancelled or skipped prerequisites do not create a draft.
Treat tags as immutable; use a new tag for fixes rather than moving an existing
release tag. Review all outputs and physical-validation gates before publishing.

Separate release attachments are the fabrication ZIP, `remake-schematic.pdf`,
`remake-left.png`, `remake-right.png`, `remake-left.step`, `remake-right.step`,
`remake-model-coverage.json`, `case-v1.0-left.step`, `case-v1.0-right.step` and
`SHA256SUMS`. **PCB v0.3 uses Case v1.0**, not Case v0.2. The checksum gate
requires and verifies every payload before draft creation. None of the previews
or case exports go in the JLCPCB ZIP.

PNGs show each half's typing face. The `remake-*.step` assembly files use the
**same native PCB frame**; the right population is on B, so flip the entire
imported right assembly to put its typing face upward. Both are **partial mechanical models**: the coverage
JSON identifies missing geometry, the provisional controller gap and model
licences/notices. Do not design a tight case without checking the real stack.

Case STEP files contain only the final `Body` (left) or `Right` mirror from
the matching `cad/case/Case-v*.FCStd` source, preserving CAD placement. They
exclude PCB/component models and construction geometry. Branch CI exports both
case versions; the release workflow selects only Case v1.0 for PCB v0.3.
CI uses checksum-pinned FreeCAD 1.1.4, recomputes each case,
rejects invalid/disconnected solids, and reads each STEP back to verify its
volume and surface area within one part per million. Native validation can
still flag tiny edges in the source; these exports are not physical-fit approval.

To export locally with the FreeCAD Python modules available:

```sh
PYTHONPATH=/usr/lib/freecad/lib python3 scripts/export-cases.py build/cases
# Export only v0.2 into a different, new directory:
PYTHONPATH=/usr/lib/freecad/lib python3 scripts/export-cases.py build/case-v0.2 --version v0.2
```

The module path varies by installation. For the official extracted AppImage,
use `PYTHONPATH=/path/to/squashfs-root/usr/lib /path/to/squashfs-root/AppRun python`
instead of the system Python command. The output directory must not exist;
failure leaves no partial bundle and the CAD sources are never saved.

When distributing boards or source, provide the source/source-location
information required by [CERN-OHL-S-2.0](../LICENSE).

Export settings reference:
[JLCPCB's KiCad Gerber/drill guide](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9).
