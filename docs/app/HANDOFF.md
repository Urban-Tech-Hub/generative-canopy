# Handoff: state of the repo session, Dec 8, 2026

Written by the session that built this repository's planning-tool scaffold (archived Dec 8, 2026), for the session that
keeps the Product Brief, the work plan and the pipeline deck. It says what this session holds, what
it understands to be decided, what is now out of step, and the changes it asks for.

This repository is public. Nothing here quotes correspondence or covers budgets or contacts; keep it
that way when editing this file.

## Update, Dec 8: design locked

Later on Dec 8 the project owner locked a new design; [ui-rescope.md](ui-rescope.md) records the
review, the choices and what changed. A setting is now a district and one of three canopy
strategies, each including the one before (street trees; streets and public land; to the 30%
goal). Three sliders with three positions steer only the third: 1 + 1 + 27 = 29 settings per
district, 87 in all, all built ahead and fully simulated (results `r5`). Planting levels, the four
earlier strategies and the heat estimate are gone. The Settings, Heat and engine-rules rows of
section 2 are updated to match, and section 5 is superseded. The rest of this file is left as
written.

## Update, later on Dec 8: four switches

The owner then asked for a rebuild of the prototype, recorded at the top of
[ui-rescope.md](ui-rescope.md). A setting is now a district and four switches in any combination
(street trees; public land; backyards and businesses; paved ground): 16 per district, 48 in all
(results `r15`; the 2040 growth model is on since `r10`, Dec 21, 2026, and the model for today's trees since `r14`, Dec 22, 2026, corrected in `r15`; config schema 5). The 30% goal is a yardstick, not a stopping point. The priorities have no
control and are the same for everyone. The rebuild is on staging and the landing page was rewritten and
published to match (Dec 8); the Brief, deck and work plan still describe three strategies and
three sliders. Where the Settings and Heat rows below say 29 and 87, read 16 and 48.

**Update, Dec 9.** The tree sites are real: Parks' empty street spaces and TNC plantable and wide
paved ground at the proposed spacing (`scripts/planting_land.py`, which must run before
`scripts/build_app_data.py`). Crowns keep their 3D shape and are see-through in the Shade and Heat
views; Who would plant shows solid colored crowns. See the README, Planting sites, for the 30%
finding and its sensitivity test. Later the same day the interface was simplified after a design
interview with the owner (`docs/app/ui-rescope.md`, last update): each view shows one picture, a
"Hold to see today" control replaces Today / Planted / Change, and the results panel is a plain
headline with four outcome cards, the exact figures moving to a Detailed outcomes panel. After the
owner tried it, the layout was reworked again: choices left, results right, the view tabs merged
into the results as topics, and the plant-first ordering removed. A second round added a Whole
district / In view switch, a Jump to list per district (`scripts/build_jump_to.py`, writing
`config/jump_to.json`; run it before `build_app_data.py`), a Clear choices button, green new trees in
Shade and Heat, and dropped the heat-cell outlines (ui-rescope.md, last update).

## 1. What this session holds

- **The repository**, branch `claude/aws-stack-scaffolding-ebsvxh` (no pull request open). Last
  commits: `98506cb` (shade decisions of Dec 7, in the docs) and `2d1d9e9` (a note that those
  decisions are superseded in part), plus the commit that adds this file. `main` is unchanged since
  Dec 4.
- **The scaffold**: a static-first planning tool on synthetic data. Python pipeline (Select → Shade →
  Heat → Summarize), an AWS SAM stack, and a React + MapLibre + deck.gl app. [README.md](README.md)
  describes it; [known-issues.md](known-issues.md) lists what is wrong or unfinished.
- **Product Brief and deck**: this session last edited both on Dec 7. Everything after that
  (the Brief's 14 suggestions of Dec 8, 00:09 UTC, and the deck's new slide 4) is the other
  session's work. This session has changed neither since, and its local copy of the deck is stale,
  so it will not publish to the deck.
- **A private page of four shade decisions** (Dec 7). It is superseded. Ignore it.

## 2. Decisions as this session understands them

Check these against your own record and tell the user where they differ.

| Topic | Decision | Decided | In the code? |
|---|---|---|---|
| Settings | Three canopy strategies, each including the one before; three sliders (three positions each) that apply to the third only: 29 per district, 87 in all. Every setting is built ahead and served as stored files. Replaces the Dec 5 count of 2,916 per district (8,748 in all) | Dec 8 (locked) | Yes in the pipeline and config; the app is being brought in line |
| Heat | Infrared.city standard UTCI. All 29 settings per district plus a baseline are simulated (proposed Dec 8, to settle with the heat budget); no estimated heat, so no Simulated or Estimated label. No paid engine runs while people use the tool | Dec 5, revised Dec 8 | Partly. Every setting is a full run of the stand-in engine; no Infrared.city key or request mapping |
| Shade on streets | Technion's SI per street and SAI per sidewalk, from the lab's prediction model, for every planting plan. No full simulation runs are planned. Future values are labelled as predictions. The lab is credited wherever SI and SAI appear | Dec 7 (evening) | No. No engine reads the lab's street tables yet |
| Technion's calculator | Not the public tool. Developing it as an expert tool for planners and officials is a separate workstream | Dec 7 | n/a |
| Shade off the street | UTH's own shade engine, for the whole 3D model; its figures carry their own names and stay separate from SI and SAI | Dec 7 | Partly. A geometric stand-in exists |
| UTH shade engine rules | After planting = `1 - (1 - today)(1 - new)`. Hours 8 AM to 5 PM daylight time (the ten hours SAI counts). Figures of record built ahead; the browser draws new-crown shadows | Dec 7 | Partly. Hours are 8 to 17; hourly shade is still stored per setting and drawn on sidewalks only |
| Who runs what | UTH holds the pipeline, the public interface and hosting | Standing | Yes |

## 3. New information from the lab, Dec 8

This arrived after the Brief and the deck were last edited. Technical points only:

1. **What the prediction model takes.** For each street or sidewalk segment: today's SI or SAI and
   the segment's tree canopy cover ratio (TCCR). It predicts the index when TCCR rises or falls. Each
   planting plan can be turned into a future TCCR per segment, provided UTH uses the lab's street
   and sidewalk segments. The model needs no change for this and returns results at once; nothing
   has to be calculated ahead on the lab's side.
2. **SI off the street.** SI and SAI come from irradiance maps that cover each whole district at
   pixel level. So the lab can produce an average SI for any open space, public or private, if UTH
   supplies the polygons. The lab asked whether UTH can supply such a layer.
3. **SAI off the street.** SAI was defined for sidewalks (the hours in which at least half the
   sidewalk's area is shaded). An open-space version needs an agreed definition of acceptable shade.
4. **A prediction model for open spaces** could be trained once that measure is agreed. It is harder
   than the street model, because the range of layouts to train on is harder to define.
5. **Fixed plans.** Because the planting plans are set without regard to the shade they produce,
   some plans will still show low SI or SAI after planting.
6. The call is confirmed for Dec 9.

### What this session reads into it

These are interpretations, to confirm on the call.

- **The exchange is tables, not layouts.** The Brief's decision text says UTH sends the lab the
  layout for every planting plan and gets SI and SAI back; the deck's slide 4 draws the same two
  arrows. Point 1 suggests something lighter: UTH turns each layout into canopy per segment and
  applies the model itself. That is the mechanism already written up in
  [technion-integration.md](technion-integration.md) ("How our tool uses them" and "The arithmetic"),
  read from the calculator's public files. To confirm: that the model the lab means is the same
  curves and street law the calculator publishes (tables T3 and T4 in that document).
- **"The lab runs it or shares it" looks close to settled** as: the lab shares the tables and UTH
  applies them. Still needs the lab's agreement in writing (question 1 in that document).
- **TCCR must be computed the lab's way.** Which polygon is the denominator, whether overlapping
  crowns are counted once, whether a new crown over existing canopy counts, and the mature crown
  size assumed. The calculator counts crowns whole and without overlap.
- **Where the model is evaluated.** Either in UTH's build, with results stored per setting, or in
  the browser from static tables. Both keep the rule that no server or paid engine runs while people
  use the tool. This session recommends the build, as for heat, so figures of record are the same
  for everyone and can be checked against the calculator's export.
- **UTH can supply open-space polygons.** The data package already has tax lots (MapPLUTO), Parks
  properties, and sidewalk and roadbed polygons ([datasets.md](datasets.md)). The layer to send would
  be the planting land outside streets: lot area outside buildings, parks, campuses. It should carry
  ids and land type only, with no owner names.
- **UTH's shade engine is still needed** for shade after planting off the street, since no
  open-space prediction model exists yet. The lab's SI per polygon would give it today's values to
  be checked against.
- **The interface has to show low results plainly.** There is no target-seeking in the public tool.

## 4. Changes this session asks for

### A. Product Brief

Block ids below take the prefix `me5wrkjzcwm.`.

1. **The 14 suggestions of Dec 8, 00:09 UTC** are still pending; the user decides. Four of them
   describe UTH sending layouts to the lab and the lab running or sharing the model:
   `sg_s6lggykbr0` (the decision paragraph `.46599`), `sg_4vb11bwwus` (table row 1 of `.48160`),
   `sg_tv0nws4xfp` (check item `.43836`) and `sg_vpi2wek8d1` (`.44547`). After the call they
   probably need rewording to canopy per segment (section 3).
2. **Reject or reword `sg_prko95kfy2`** (Dec 5, on the "Fast shade path" item `.22226`). Its new
   text says Technion's full runs cover the simulated configurations, which the Dec 7 decision
   removes.
3. **Paragraph `.44209`** still says "File formats for B and C are drafted in the project
   repository". The options are being deleted; it should point to
   [technion-integration.md](technion-integration.md) without naming B or C.
4. **Hourly maps of today's shade** are still requested in four places: the "Today's shade" bullet
   `.47463`, the table row `.48375`, the check item `.49257` and the engine item `.45630`. The
   request has not been raised with the lab. Keep, drop or change these once the user answers
   question 1 in section 6.
5. **Delivery paragraph `.48810`**: check it against whatever exchange is agreed on the call.
6. **To add after the call:** the open-space polygon layer UTH sends; the definition of SAI for
   open spaces as an open research question; the TCCR definition; and the note that some plans will
   show low SI or SAI.

### B. Deck (public)

Slide 4 (`dataflow-v2`): the Technion box, the two arrows ("tree layouts for every planting plan",
"predicted SI and SAI for every plan") and the footer ("the lab runs its model, or UTH does") may
change with section 3. This session suggests changing them after the call, not before.

### C. Repository docs

These still describe three options and about 6 full runs per district:

| File | What is out of step |
|---|---|
| [technion-integration.md](technion-integration.md) | "Where this fits: two shade layers, three options" and "What UTH proposes (Dec 7, 2026)"; file U2 as an input for full simulations (it still goes to Infrared.city); T7 as a firm request; questions 5 and 10 (full runs); question 4 is now partly answered; "Who does what" and "How files move". The tables T1 to T6 and the arithmetic still stand |
| [README.md](README.md) | The shade-engine paragraph ("Decided Dec 7": it takes today's shade from Technion's hourly maps as settled). Open question 2 counts seven questions for the lab; there are ten. The Technion row under "Decisions so far" still holds |
| [WAITING-ON-YOU.md](WAITING-ON-YOU.md) | Row 6 |
| [known-issues.md](known-issues.md) | "Behind the decisions", second bullet |
| [shade-drop-contract.md](shade-drop-contract.md) | The Dec 7 update note (depends on question 1 in section 6) |

This session was archived on Dec 8, 2026, at the user's request, before making these revisions.
They are open for whoever works in the repository next, after the Dec 9 call. Commit to
`claude/aws-stack-scaffolding-ebsvxh`. The session can be unarchived if its context is needed.

## 5. Code that has not caught up

No shade or heat decision since Dec 5 is in the code. The list is in
[known-issues.md](known-issues.md) ("Behind the decisions") and [heat-model.md](heat-model.md). In
short: the sliders and planting levels; the hours; an engine that reads the lab's street tables; a
shade layer over the whole scene with shadows drawn in the browser; the Simulated and Estimated
labels; and the on-demand route (since removed from the public stack, Dec 8).

## 6. Open questions for the user

1. **Today's shade off the street.** Ask the lab for hourly shade maps (30 files), for average SI per
   open-space polygon, or for both? The maps feed the picture on the map and UTH's shade engine; the
   per-polygon averages feed numbers. Without either, UTH's engine works out today's shade itself
   from buildings and existing trees.
2. **The open-space polygon layer.** Which spaces go in, and at what unit: single lots, or lots
   grouped by block and land type?
3. **Where the street model is evaluated**: in the build (recommended) or in the browser.
4. **On-demand runs** in the public stack: removed Dec 8 ([WAITING-ON-YOU.md](WAITING-ON-YOU.md), row 9).
5. **The Dec 5 suggestion cards** in the Brief are still pending.

## 7. Rules both sessions should keep

- Anything a partner can read (this repository, the deck, the Brief if shared) stays neutral and
  respectful, and credits the BDAR lab for shade analysis. Say "engine", not "plug-in".
- No correspondence, budgets, contact details or secrets in the repository. Private owner names
  never enter app data, and individual homeowners are never named.
- The user decides the interface and the pipeline. Do not act on a choice the user has not made.
