# OSHWA certification artwork

REMAKE **version 0.3** received OSHWA certification on **December 4, 2026**,
with UID **[US002880](https://certification.oshwa.org/us002880.html)**. The
schematic and both PCB silkscreen copies use this assigned UID. Certification
does not replace electrical-safety, physical-fit, RF or fabrication validation;
see the [revision validation status](../README.md#revision-validation-status).

## README artwork

The README displays [`certification-mark-US002880-stacked.svg`](assets/certification-mark-US002880-stacked.svg),
the supplied stacked certification mark for `US002880`. The SVG is preserved
unmodified, including its embedded font, and links to the public certification
record. It is subject to the same OSHWA mark-usage and licence terms listed below,
not the project's documentation licence.

## Imported library

- Source: <https://github.com/oshwa/certification-mark>
- Revision: `7abc61dda1b57641f689b63f52d2370252d8f8f5` (mark v2.6).
- `hw/lib/OSHW_Certification_Mark.kicad_sym`: only the used upstream
  `OSHW_Certification_Mark_Stacked_Medium` symbol, personalized with UID
  `US002880` and one rendering correction: the W polygon in the medium stacked symbol
  uses `outline` fill, like the other letters, instead of `background` fill.
  The supplied polygon geometry and proportions are unchanged. The schematic
  cache includes the same correction.
- `hw/lib/OSHW-Certification-Mark-Stacked_8x7mm_SilkScreen.kicad_mod`:
  only the used upstream footprint,
  copied without modification, retaining the upstream `XX000000` placeholder.
  Both placed PCB copies have user text `US002880`. Other sizes, layouts, copper
  and solder-mask variants are intentionally omitted.
- Mark usage: <https://certification.oshwa.org/mark-usage.html>
- Licence agreement: <https://certification.oshwa.org/license-agreement.html>

The certification mark is subject to OSHWA's separate trademark/licence
terms, not REMAKE's CERN-OHL or documentation licence. Upstream does not
permit derivative artwork; preserve the supplied graphic and proportions.

## Editable placements

The PCB uses the upstream `OSHW-Certification-Mark-Stacked_8x7mm_SilkScreen`
footprint below the REMAKE logo, alongside `remake-footprints:OSHW_Gear_4mm`, a uniformly scaled (2/3)
copy of KiCad's `Symbol:OSHW-Symbol_6.7x6mm_SilkScreen` gear. The smaller gear
fits the exposed branding area without clipping. Both are placed
on both silkscreen faces, with the back
copies mirrored for the reversible assembly. The footprints are
board-only and excluded from BOM and position files. Copyright and revision
remain separate, editable silkscreen annotations. The REMAKE footprint lives
at `hw/lib/Logo_REMAKE.kicad_mod` and uses `remake-footprints:Logo_REMAKE`.
All project-local footprints share `hw/lib/` and the `remake-footprints`
library, including the certification mark and generic gear. The separate
`OSHW_Certification_Mark` symbol library also lives in `hw/lib/`.

The schematic uses `Graphic:Logo_Open_Hardware_Small` above
`OSHW_Certification_Mark:OSHW_Certification_Mark_Stacked_Medium`, in the blank
area beside the title block. Both are schematic-only and excluded from BOM
and simulation; a schematic-to-PCB update should not create duplicate logos.

The generic gear source is from the KiCad community's footprint library
installed with KiCad 10.0.8:
<https://gitlab.com/kicad/libraries/kicad-footprints/-/blob/master/Symbol.pretty/OSHW-Symbol_6.7x6mm_SilkScreen.kicad_mod>.
Only polygon coordinates are uniformly scaled; the gear has no pads or
electrical orientation. Its local footprint is licensed under
CC-BY-SA-4.0 with the KiCad design-use exception. See
`hw/lib/OSHW_Gear_LICENSE.md`.

To adjust positioning, move each gear and certification footprint separately
in PCB Editor. The UID is footprint user text and must remain `US002880` on
both PCB copies. When adding or updating a footprint from the upstream library,
check that the placed UID is not reset to its `XX000000` placeholder.
The schematic's UID is text in the certification symbol; both the project-local
symbol library and the schematic's cached copy contain `US002880`. Keep those
copies consistent when editing through the Symbol Editor. Preserve the mark's
graphic and proportions.
