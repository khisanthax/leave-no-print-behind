# What real camera images show

**14 December update.** The [expanded study](recognition.md) adds visual segmentation, recognition and surface-return results, with quality-screened and raw calls reported separately. Preserve the historical replay below as originally measured.

2026-12-13 · [Case ledger](real-evidence.csv) · [Offline methods](../tests/real_evidence.py) · [Mechanism tests](../tests/test_real_evidence.py) · [Scoring](pilot.md#occupied-bed)

**Keep the completion photo passive.** The A/C comparison localized a change on all five occupied placements in replay. None of the three new methods or the [previous template](completion-study.md) changed a decision. Ten of 22 empty development observations also triggered a localized hold. A hold cannot establish object recognition. No qualified physical detection rate, live interruption rate or justification for changing admission follows from these data.

## Which evidence counts

The owner now requires real observations to drive detector selection. The fixed camera positions, ordinary parking, freshness and combined coverage requirements stay in effect. No inserted parts, synthetic scores, live jobs submitted by the study, setup changes or admission changes. Real imagery also has limits. A completed job record cannot identify what remained on a plate. A downloaded image cannot prove its own exposure time.

| Private inventory | Qualification and use |
| --- | --- |
| 245 archived stills across six angles | Verified source digests and ordered request or receipt times. Joined to available job intervals. Excluded 60 overlapping observations from empty or retained scores. Kept context and repeated views together. |
| 12 new stills from an existing view | Two in progress and ten after a naturally completed job. Visual progression, job history and the camera overlay support retention for about ten minutes. Overlay times are approximate. |
| 472 available timelapses across three sources | Purposive sample of 4, 16 and 9 jobs respectively. Preserved 29 original videos, hashes, frame indices and job chronology. All 29 remain outside the comparison denominator. |
| Other recorder sources | No recordings in two local PrinterNVR checkouts. Default local endpoint unavailable. Other storage was not established. |
| 34 comparisons | 11 occupied observations, 22 post-removal empty observations and one earlier empty stress control. Each uses five distinct image hashes for A1, A2, B, C1 and C2. Multiple angles or times never create more placements. |

Reviewed opening, intermediate, penultimate and terminal frames alongside uniquely matched completed histories and file close times. Visible forms include low groups, upright pieces, broad shells and open structures, in light, dark, gray and saturated colors, with changes of illumination, glare, night mode and head position. Filenames suggest 23 PETG and six PLA jobs. Material and physical dimensions were not independently verified. Visual review judged the terminal object clear in 25, partial in two and uncertain in two. Four terminal pairs differed by less than 0.2 mean absolute RGB levels. Neither near-duplicates nor visibly different frames establish a post-job inspection. No clip supplied a verified empty reference, completion, later pre-start pair and comparable removal control together. Archive visibility is context only.

### Chronology correction

A late two-view series previously treated as empty in the [completion study](completion-study.md#6-private-fixed-camera-replay) overlapped another job. One view had a disturbance, the other a localized hold. Both are excluded. Exact extrusion onset is unknown. Earlier lighting tables preserve what the software returned on the files. Reuse only audited cases for bed-state claims. The same check excluded other active intervals and recovered an occupied post-completion burst under a lighting label. An idle interval alone also cannot prove removal. The private chronology includes the conflicting views.

### Splits and controls

- D01–D28 use three owner-staged placements S1–S3. A is an earlier clear pair. B is the second occupied photograph. Retained C is the third and fourth in that burst. The first post-removal C pair per camera is the primary control. Subsequent pairs test repeatability, lighting and wall shadows. Use paired observations, never the best later match in place of an immediate failed control. The earlier study used a post-removal A.
- D29 is one historical natural completion H1. The object is visible after the recorded finish and before another start. B and C share one short post-job burst. There is no equivalent verified post-removal pair for that job.
- N02–N05 keep a later job N1 and its new capture session together. C shows the same retained parts roughly one, four, seven and ten minutes after B. N01 deliberately uses an earlier empty as C. It matched, but time runs backwards for that control. It cannot establish removal and is excluded from rates.
- The development and later comparison rows use 77 and 13 distinct image digests respectively with zero shared files. Older reference and control material had been available in earlier work. The later reference also comes from a multi-printer collection used for other angles in development. Only the new job and its occupied capture session were reserved. The first reserved run preceded a mask-boundary correction. The final rerun is a regression check. **No untouched whole A/B/C validation sequence was available.** There was no verified C immediately before the next print. Keep future jobs, controls and entire capture sessions separate across all views before tuning.

## Identical-input results

The baseline is the production per-view check with acquisition validity assumed for optical replay. A localized response is an obstruction signal. A match on occupied C is a visible miss. Movement, quality failures and missing evidence cannot earn detection credit. The following conservative accounting requires usable geometry and a comparable passing removal control for the arrangement. It does not count as a physical pilot.

| Category and arrangement | Placements | Localized in at least one view | Credited detections | Observed matches on occupied beds | Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: |
| Open or multipart, one view (S1, H1, N1) | 3 | 3/3 | 0/3 | 0/3 | 3/3 |
| Open or multipart, three views (S2) | 1 | 1/1 | 0/1 | 0/1 | 1/1 |
| Bulky, two views (S3) | 1 | 1/1 | 0/1 | 0/1 | 1/1 |
| Tall narrow, long rail, broad shallow, translucent or other untested conditions | 0 | — | — | — | — |

All 11 occupied observations triggered local texture change. S1 and S2 also produced localized alarms immediately after removal. S3 had a useful contrast at C2, where the occupied view localized and all three empty pairs matched. C1 was disturbed on removal and later disagreed on geometry. Neither natural job had the required control. No claim of 99% detection in any category.

| Development view | Empty pairs | Matches | Localized false alarms | Other interruptions | Staged B support, prior / contour / plate rank / scene rank |
| --- | ---: | ---: | ---: | ---: | --- |
| A1 | 2 | 0 | 2 | 0 | yes / yes / yes / yes |
| B1 | 6 | 3 | 3 | 0 | ? / ? / ? / ? |
| B2 | 4 | 3 | 1 | 0 | ? / yes / yes / yes |
| B3 | 4 | 0 | 4 | 0 | unavailable for all |
| C1 | 3 | 0 | 0 | 3 | ? / yes / ? / ? |
| C2 | 3 | 3 | 0 | 0 | yes / yes / yes / yes |

Of the 22 repeated empty comparisons, 9 matched (40.9%), 10 localized (45.5%) and 3 had other interruptions (13.6%, one disturbance and two scene disagreements). Four localized alarms had reference glare gaps. Counting alarms by the first positive diagnostic branch gives three weak boundaries, six local contrast losses and one texture loss. These identify software triggers. Physical causes such as exposure, reflections and shadows cannot always be separated. In the two wall observations with this earlier A, one matched and one triggered a weak boundary.

## What the experimental comparisons add

The original checker compares the verified A pair with both C images. For the optional signal, recreate the existing passive JPEG layout from actual B pixels, including thumbnail scaling and compression. Supply the group, source order, dimensions, pose and revision binding as test assumptions. No deployed completion file supplies that full binding. An unbound or unusable B stays neutral. The methods retain all baseline holds. They can only add a research flag to a baseline match.

| Evidence added to A/C | Staged occupied views supported | Natural occupied jobs supported | Empty support | Decisions changed |
| --- | ---: | ---: | ---: | ---: |
| Prior signed color template | 2/6 | 2/2 | 0/22 | 0/34 |
| New signed contours on projected plate | 4/6 | 2/2 | 0/22 | 0/34 |
| New local intensity order on projected plate | 3/6 | 2/2 | 0/22 | 0/34 |
| New local intensity order in structural scene | 3/6 | 2/2 | 0/22 | 0/34 |

Support means repeatable features. Object identity remains unproven. A question mark in the view table means uncertain. On empty observations each new method had 15 uncertain and seven unavailable signals. Five of those 15 were local returns for the prior template. None authorized clearance. The unavailable cases were four clipped B panels and three baseline interruptions. All methods used the same photographs, references and masks for a given method domain. No camera gets extra credit for its frame count.

- **Contours** compare signed gradients along four directions. **Rank** compares each center with eight neighbors using ternary intensity order. Suppress pre-existing weak marks, require local groups, and require agreement at the same positions in both C images. No learned model, registration search or operator-drawn object boxes.
- A bed projection can crop a substantial part of a vertical face. The scene experiment intersects existing structural regions for A with B and both C frames. In B2, 98 of 100 selected scene pixels matched versus 29 of 40 on the plate. In C1 only a sliver survived projection. A contour response alone is weak evidence. Some scene matches also fell on hardware.
- Independent AI review found an omitted implicit projection and spurious support from a brightened line. The revision restored both projections and screened prior detail. Further review found masked neighbors could influence a valid center. Requiring each directional endpoint to be visible changed B1 scene support to uncertain. Only 30 selected pixels remained, below the 32-pixel research minimum, despite 29 agreeing. All cases were rerun. These restrictions apply only to optional evidence.
- No new service, mandatory calibration, warning or user action. No recovery of a miss or reduction in interruptions. Disappearance can also mean relocation. An unrelated change can repeat. Keep the existing behavior.

## Replaying a privately labeled case

Use the existing development dependencies and a local checkout. Keep the private data outside Git. In the example, `a` and `c` are pairs of PIL RGB images, `spec` is that view's original outline, `names` are the ordered camera names in the same arrangement and `panels` their second B images. `index` selects the view. Use the same test identity consistently. The flag `valid=True` isolates optics in replay. It cannot qualify a real acquisition.

```python
from tests import completion, real_evidence as study

def replay(a, panels, c, names, index, spec, group):
    name = names[index]
    frames, gaps = study.reference(study.view(a, spec, name), spec)
    binding = completion.Binding(group, "plate", "rev", "park", tuple(names),
                                 tuple(image.size for image in panels))
    photo = completion.simulate(binding, panels)
    prior, signals = study.probe(study.view(c, spec, name), spec, frames,
                                 photo, binding, valid=True, index=index)
    votes = {}
    for method in ("contour", "rank", "scene"):
        signal = signals.get(method)
        votes[method] = (signal.vote if signal else "unavailable",
                         study.decision(prior.baseline, signal))
    return gaps, prior, votes
```

Record calibration exceptions explicitly. Preserve gaps even when the checker reports a localized change. The ledger lists the baseline, all four B votes and positive branch observations in order. Every augmented outcome equaled its baseline. Private originals, file mappings, annotated PDF and extract indexes remain local. Public tests can verify mechanics, not recreate the private scenes.

## Acceptance and next evidence

Software checks passed locally with 135 unit tests including five focused experiments. Synthetic regression guards behavior only. No runtime, installer or interface changed. Native and browser integration were outside this offline change. Product acceptance remains open.

Prioritize genuine sequences in ordinary use on fixed views. Reserve complete sessions before comparison. Seek an earlier verified empty pair, a bound completion, later retained and removed observations in the same normal park and light, and a genuine pre-start check. Include changes of light with and without the part, moved parts, ambiguous edge locations and substantial tall and broad low shapes. Track location evidence separately from hardware. A method must show added detection or fewer empty interruptions without losing protection on independent jobs. Any admission use, policy change, live deployment or profile promotion needs owner approval.
