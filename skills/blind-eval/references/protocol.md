# Blind evaluation: briefs, records and report template

## Brief for the blind-set author

Send this, filled in, to the person or sub-agent who writes the blind set.
Send nothing else: no code, no dev set, no examples of current errors, no
threshold, no description of how the engine works.

```
You are writing test cases for <task in one sentence>.

Unit: <one item | a pair of items>.
Positive means: <definition>.
Negative means: <definition>.
Rulings on awkward cases:
  - <case>: <positive | negative>
  - <case>: <positive | negative>

Please write <N> cases:
  - about <P> positives, covering <the kinds of variation that matter>;
  - about <H> hard negatives: cases that look positive but are not;
  - about <E> easy negatives.
Use realistic data of the kind the tool will meet. Do not use real private
data. Do not ask how the tool works; write what you think it should handle.

Format: CSV with header <columns>, gold, where gold is 1 or 0.
Add a "note" column when a label needs a reason.
```

When the author is a sub-agent, start it fresh with only this brief. A
sub-agent that inherits the conversation has seen the implementation and is
not independent.

## Freeze record

Write this before opening the blind set and keep it with the results.

```
Engine version:      <commit hash or file hash>
Threshold:           <value>, chosen on dev set <name>, <date>
Blind set:           <file>, <N> cases, written by <role>, received <date>
Blind set opened:    <date>
Runs on blind set:   1
```

## Report template

```
## Evaluation

Task: <one sentence>. Positive = <definition>.

| Set            | Author              | Cases | Positives | Use        |
|----------------|---------------------|-------|-----------|------------|
| dev            | <who>               |       |           | tuning     |
| blind          | <who, independent>  |       |           | one run    |

Engine <version>, threshold <t> fixed on dev before the blind set was opened.

| System                         | Threshold      | TP | FP | FN | TN | P | R | F1 |
|--------------------------------|----------------|----|----|----|----|---|---|----|
| this engine (blind)            | <t>, frozen    |    |    |    |    |   |   |    |
| baseline A (blind)             | best for A     |    |    |    |    |   |   |    |
| this engine (dev, tuned)       | <t>            |    |    |    |    |   |   |    |

Baselines are reported at their best-F1 threshold on the blind set.

### False positives (all)
<score>  <item>  <one-line reason if known>

### False negatives (all)
<score>  <item>  <one-line reason if known>

### Limits
<set size, coverage gaps, anything not independent, anything not tested>
```

## Ways the protocol gets broken

| What happened | Why it matters | What to do |
|---|---|---|
| The engine author wrote the "blind" set | They avoid cases they know fail, without meaning to | Call it held-out, or get an independent set |
| The blind set was run, a bug was fixed, it was run again, the second number was reported | The fix was chosen using blind labels | Report the first run; the set is now dev |
| The threshold was picked after seeing blind scores | It is the oracle threshold | Report it only as an upper bound |
| The baseline ran at its default threshold | The comparison measures threshold choice | Give the baseline its best threshold |
| Only aggregate numbers were published | Readers cannot see what kind of errors remain | List every miss |
| "Wrong" gold labels were fixed only where the engine disagreed | Corrections flow one way, toward the engine | Re-check a sample of agreed cases too; report both numbers |
| Blind cases were paraphrased from dev cases | Near-duplicates leak | Check for overlap before the run; drop duplicates and say so |
| The blind set has no hard negatives | Precision looks perfect | Set quotas in the brief |

## Small sets

A blind set of a few dozen cases is still worth having, but say how small it
is and report counts. With 20 positives, recall can only take values in
steps of 5 points; a difference of one or two cases between systems is not
evidence that one is better.
