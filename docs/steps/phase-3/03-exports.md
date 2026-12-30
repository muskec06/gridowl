# 03 — Export files

**Goal:** What must be typed into the market screens today comes out as a file they accept.
Read: docs/integrations/epias-gop.md, tpys-dgp.md.

**To do**
- Hourly offer as Excel; schedule notification (KGÜP) as CSV; only from an approved offer or plan, the file names its version.
- Layouts are described in one place each; as long as no template of the owner has been seen, they are marked as assumed in the integration notes and on the page.
- Every export writes an audit row (who, when, version, file hash).

**Done when:** check clean; files read back equal the offer; pushed.

**Out of scope:** upload to any market system.
Needed from the owner: an empty template of each screen (no real values).
