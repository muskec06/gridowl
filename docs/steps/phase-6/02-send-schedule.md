# 02 — Send an approved schedule

**Goal:** A person sends the KGÜP and the EAK of a unit and sees that TPYS holds the same numbers.
Read: docs/ui.md (Generation), D-055, D-056, `offers/sending.py`.

**To do**
- Claim, typed confirmation, read-back and unknown outcome as for offers; move what both share to one place first, with the offer tests unchanged.
- KGÜP from the approved plans of a unit's plants, or from the approved offer of a consumption unit (negative); EAK from the availability.
- KGÜP above EAK is refused before sending. Today: the step is done when TPYS holds the approved numbers; notification on trouble.

**Done when:** check clean; tests for a double click, a lost answer, a closed window and a viewer; page check; pushed.

**Out of scope:** justified EAK updates, `auto`.
