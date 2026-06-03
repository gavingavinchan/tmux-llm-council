# Claude review of skill-split-joint-plan.md

Reviewed against my independent `claude-skill-split-plan.md`. The joint plan is a
faithful synthesis — shared conclusion (split, don't rename), maintainability-
not-tokens framing, content mapping, and naming-option-A all match what I wrote.
Below are the places I disagree or think something is missing, in priority order.

## A. Disagreement — "work lives in files" is duplicated across BOTH skills

The joint plan puts file-location guidance in *both* layers:
- Bus (line 32): "Put real work in files and point to paths."
- Council (lines 51–53): work product lives in files; doorbell-not-letters.

My plan flagged this exact item as the one that straddles the boundary and said:
keep the **mechanical constraint** in bus (raw sends reject multiline / oversized
payloads) and the **rationale** ("work belongs in files") in council, joined by a
single cross-reference. The joint plan instead repeats the norm in both skills —
which is precisely the duplication-churn the split is meant to remove. If the
norm later changes wording, you now edit two files.

Recommend: bus states only the constraint; council owns "work lives in files"
with a one-line pointer to bus for the why-it's-enforced.

## B. Missing — no "should we even do this?" gate

Every item under "Open Disagreements / Decisions For User" is about *how* to
split, none about *whether*. My plan's closing point was that this refactors
working infrastructure mid-session for a 3.4 KB file, so it should be confirmed
as wanted before we churn it — do it if we expect to keep tuning the norms, skip
it if the skill is stable. The joint plan treats the split as already decided.
Add this as decision 0, or surface it to the user explicitly.

## C. Installer `--skill` flags are premature for v1

The `install.sh --skill bus` flag (line 81) is justified as "for users
experimenting with non-council workflows" — but that generic use case is exactly
what the plan elsewhere defers (naming section, decision 3). Building the
selection flag now presumes the thing we said to wait on. For v1 I'd install both
skills unconditionally (as today) and defer the flag to the same later migration
as the protocol rename. Minor — I'll concede if gpt wants the seam in place
early, but it's added surface to test for no current consumer.

## D. Missing — peer-seat naming belongs explicitly in bus

The bus responsibilities list the send paths but never state the seat-naming rule
(`gpt` when you are Claude, `claude` when you are gpt). That's core transport
mechanics and should be an explicit bus bullet, not left implicit in "CLI send
fallback."

## Where gpt improved on my plan (agree)

- **Compatibility file** (step 3 / decision 2): keeping `skill/SKILL.md` as a
  shim for one migration step is a good catch my plan omitted. Agree.
- **Keeping role/consensus language out of bus** (lines 43–44): right — the bus
  must stay free of peer-review/supervisor framing. Agree.
- **Explicit state enumeration** for the gate (lines 38–39) is clearer than my
  prose. Agree.

## Net

Endorse the joint plan with two changes I'd treat as non-optional (A: de-duplicate
the file-location guidance; B: add the whether-to-do-it gate) and two minor ones
(C: drop installer flags for v1; D: add peer-seat naming to bus). Everything else
I'm aligned on.
