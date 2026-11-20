# Strands Decider for character decisions

Goal: replace three hand-written rules in the bot with a calibrated decision model
([strands-decider](https://github.com/strands-labs/strands-decider)), and fine-tune it only if
the released models fall short on our own data. Phases follow the repo's
`skills/customize-decider/SKILL.md`.

Paths:

- decider checkout + venv: `/home/ec2-user/decider` (`.venv`, Python 3.12, CPU torch)
- work dir (data, eval sets, results, log; not in git): `/home/ec2-user/decider-work`
- raw decision log written by the bot: `bot/decisions.jsonl` (gitignored, `*.jsonl`)

## Decisions

| id | where in the bot | question type | label |
|----|------------------|---------------|-------|
| D1 | `tactics.fight`, before the first swing | `score`: safe / hard / dangerous / deadly | fight outcome |
| D2 | `tactics._fight` loop, during the fight | `noul`: retreat now? | did the character die in this fight |
| D3 | `brain.pick_focus`, when there are 2+ candidates | `noul` per candidate, pick the highest P(yes) | was the quest turned in within 30 min without being parked |

### D1 danger (score)

Instruction: "If the party attacks this target now, how dangerous is the fight for this character?"

| level | label rule (from `outcome`) |
|-------|-----------------------------|
| 0 safe | killed, `hp_lost` < 25 |
| 1 hard | killed, 25 <= `hp_lost` < 50 |
| 2 dangerous | survived, `hp_lost` >= 50 |
| 3 deadly | `died`, or not killed with `hp_min` < 20 |

Rows with `unreachable` or not `engaged` are dropped (no fight happened).
Use: today's rule keeps attacking anything `quest_too_hard` / aggro radius allows. With the
decider: level >= 2 at confidence >= 0.9 -> skip the target or wait for the party.

### D2 retreat (noul)

Instruction: "Should this character stop attacking and retreat now?"
State: the D1 snapshot plus the trace up to time t (my HP, power, target HP, attackers, distance).
One row per fight at the first sample where HP < 60 (and a second at HP < 35); label true when
the character died in that fight (cross-check `bot/deaths.jsonl` by name and time).
Use: P(yes) >= 0.8 -> flee / bandage / potion logic; shadow mode first.

### D3 quest focus (noul per candidate)

Instruction: "If the party works on this quest now, will it be turned in within 30 minutes?"
State: party members (class, level, HP), zone, and the candidate (level, how many members share
it, progress per member, class quest, lagging teammate, too-hard flag).
Label for the chosen quest: a `quest` event `turned_in` for it within 30 min of the `focus`
row and no `parked` event in between. Only the chosen candidate gets an observed label
(selection bias); the other candidates are used as negatives only when they are later picked
and fail.
Use: rank the candidates by P(yes) instead of the fixed sort key in `pick_focus`.

## Combat decisions (D4-D6, logging since 2026-11-20)

Every 2 s per fighting character, `bot/combat_decisions.jsonl` gets a `tick` row (log-only; the bot's
behaviour does not change). Each row holds:

- me: class, level, role (tank / healer / melee / ranged), HP, power, combo, stance, auras, attackers on me;
- every hostile within 30 yd (up to 10): level, HP, distance, elite / caster, who it is hitting
  (`on`), `loose` (OT: hitting a healer or ranged, or not the tank), CC assignment from the fight plan,
  `aggro_margin` (distance minus aggro radius for mobs not yet in the fight), `near` (mobs within 8 yd
  of it: AoE cluster); `aoe_near_me`;
- teammates: role, HP, power, distance, how many mobs hit them;
- the leader's fight plan: focus, CC assignments, interrupter;
- the combat spells known, tagged from spell_template (damage / aoe / cc / heal / dispel / buff /
  party_buff / debuff / defensive / taunt / interrupt / threat_drop / snare / gap_close / resource),
  with ready (off cooldown) and affordable flags;
- every action since the previous tick (cast / move_to / attack / target switch), with the bot rule
  that issued it (rotation, heal, cc, taunt, interrupt, potion, position, pull, fight) and any error.

Pull choice (D6) is on the fight row in `bot/decisions.jsonl`: `snap.pull` lists the candidates
`tactics.pick_target` compared (level, distance, isolation = mobs that would join), and
`outcome.max_attackers` says how many actually joined.

Decisions to train from these rows:

| id | question | options | label (to decide before training) |
|----|----------|---------|-----------------------------------|
| D4 | which spell to cast now | ready + affordable spells, plus "auto attack only" | outcome of the next 4-6 s: target HP drop per second, my / party HP, power spent, errors; fight result |
| D5 | where to stand / whether to move | stay, close in, back off to range, get behind, move away from a cluster | whether new mobs joined or I was hit in the next ticks |
| D6 | which mob to pull | pick_target candidates | `max_attackers` of the fight (1 = clean pull) |

The open problem is that only the rule's own choice has an outcome (selection bias): the bot always casts
what its rotation says, so the data cannot show what another spell would have done. Options: a small,
safe exploration rate (a different ready spell in easy fights), or an LLM teacher labelling offline
(data leaves the machine). Both need the user's decision.

## Phases


Pilot first (decided 2026-11-19): sampling ran at about 16 fights/h and dangerous fights are rare,
so a full eval set would take about two weeks. Phases 2-4 run first on a pilot set of 500 rows
per decision (250 test + 250 calibration) with at least 50 rare-label rows, expected after 3-4 days.
Its intervals are wide; it answers only whether the released models are far from usable and whether
the full run and fine-tuning are worth it. The dashboard's Decider tab shows the pilot targets.

| phase | output | gate |
|-------|--------|------|
| 0 setup | decider installed, CPU latency measured | latency acceptable for each decision |
| 1 task card | `decider-work/task-card.md` | wording agreed |
| 2 collect + eval set | `decisions.jsonl` -> `decider-work/eval/` frozen with SHA256SUMS | >= 1000 test + 1000 calib rows per decision, time split, one fight = one side |
| 3 baselines | `decider-work/baselines.md` | majority class, current rule, released models, recalibrated models on the same rows |
| 4 decision | `decider-work/decision.md` | user picks: reword / recalibrate / bigger model / fine-tune |
| 5 training data | `decider-work/train/` frozen | zero overlap with eval, instruction variants, public corpus mixed in |
| 6 train | 3 seeds on a rented NVIDIA GPU host | smoke run ok, healthy loss (host and cost decided by the user) |
| 7 soup, calibrate, compare | `decider-work/results.md` | McNemar paired test beats the phase-3 best |
| 8 ship | `wow-decider` systemd unit on 127.0.0.1, bot calls with timeout + rule fallback | shadow mode 1-2 days, then act at thresholds; KPIs on the dashboard |

## Risks

- Dangerous fights are rare (58 of 1558 fights lost >= 25% HP; 15 deaths). Judge by the
  majority-class baseline and the recall of levels 2-3, not raw accuracy. Do not reweight.
- The party levels up and changes zones: re-sample and re-check monthly or after a zone change.
- CPU latency: 2B on the 16-core Graviton answers 2 questions on a ~330-token state in ~1.6 s
  while the bot runs. Fine for D1/D3 (once per decision); D2 must be sampled every few seconds,
  not every tick.
- Data leaves the machine only for phase 6 (S3 upload to the GPU host), done by the user.
