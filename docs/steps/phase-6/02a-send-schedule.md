# 02a — Send an approved schedule: backend

**Goal:** A person's request gives the KGÜP or the EAK of a unit to TPYS, and it is read back.
Read: D-055, D-056, D-059, `offers/sending.py`.

**To do**
- Claim, typed confirmation, read-back and unknown outcome as for offers; move what both share to one place first, with the offer tests unchanged.
- KGÜP from the approved plans of a unit's plants, or from the approved offer of a consumption unit (negative); EAK from the availability.
- KGÜP above EAK is refused before sending.

**Done when:** check clean; tests for a double click, a lost answer, a closed window and a viewer; pushed.

**Out of scope:** pages, justified EAK updates, `auto`.
