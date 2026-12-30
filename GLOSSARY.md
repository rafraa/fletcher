# Fletcher

Fletcher is a drum assistant that writes, varies and analyses drum parts from plain-language requests. This glossary fixes the words we use for drums, requests and evaluation.

## Drums

**Pattern**:
A drum part of one or more bars, made of hits on a grid. It is the thing Fletcher generates, edits and plays back.
_Avoid_: Beat, loop, groove (for the object itself)

**Groove**:
The feel of a pattern: where hits land relative to the grid and how hard they are played.
_Avoid_: Vibe, swing (swing is one kind of groove)

**Bar**:
One measure of music. In v0.1 every bar is in 4/4 time and divided into 16 steps.
_Avoid_: Measure

**Step**:
One sixteenth-note position on the grid; a bar has 16 steps in 4/4.
_Avoid_: Tick, slot

**Voice**:
One of the nine drum types a pattern can use: kick, snare, closed hi-hat, open hi-hat, low tom, mid tom, high tom, crash, ride.
_Avoid_: Instrument, drum class, track

**Hit**:
A single strike of one voice, with a position and a velocity.
_Avoid_: Note, onset, event

**Velocity**:
How hard a hit is played, from very soft to full force.
_Avoid_: Volume, loudness, dynamics

**Microtiming**:
How far a hit lands ahead of or behind its step.
_Avoid_: Offset, timing error, swing

**Ghost note**:
A snare hit much softer than the main snare hits of the same pattern, adding texture between them.

**Density**:
How many steps a voice, or a group of voices such as the hi-hats, plays per bar. It is **busy** or **sparse** when that is clearly above or below what drummers usually play.
_Avoid_: Complexity, intensity

**Swing**:
How late the sixteenths between eighth notes are played. With none, the sixteenths are **straight**.
_Avoid_: Shuffle (a style), groove, feel

**Syncopation**:
Kick and snare hits on weak steps, followed by silence where the stronger beat would be.

**Fill**:
A short passage, usually the last beat or bar before a new section, that breaks from the repeating pattern.
_Avoid_: Break, transition

**Humanize**:
To give a pattern a human groove by changing microtiming and velocity, without changing which hits it contains.
_Avoid_: Randomize, quantize (quantize is the opposite)

**Style**:
The genre label of a pattern, such as rock, funk, jazz or hip-hop.
_Avoid_: Genre tag, category

**Feel**:
A description of a groove's timing character: laid-back (behind the beat), on top (right on the beat), or pushed (ahead of the beat). The beat is where drummers normally play it, which is slightly early.

## Requests

**Description**:
The plain-language text that says what pattern is wanted, such as "busy hats, laid-back funk at 100 BPM".
_Avoid_: Prompt (for the user's text), caption, query

**Direct request**:
A request one model call can satisfy, such as a single pattern with a given style, tempo and length.

**Agent request**:
A request that needs several steps or a check, such as sections, fills at given bars, edits, or "make sure it is in tempo".
_Avoid_: Complex request, multi-step prompt

**Prompt adherence**:
How well a generated pattern matches the measurable parts of its description, such as tempo, length, density per voice and feel.
_Avoid_: Prompt following, instruction accuracy

## Evaluation

**Realness test**:
A classifier trained to tell real patterns from generated ones; generated patterns pass when it does no better than chance.
_Avoid_: Turing test, discriminator score

**Baseline**:
A reference that a fine-tuned model must beat on the same evaluation: a prompted model without fine-tuning, a larger prompted model, retrieval of a matching real pattern, or a random real pattern.

**Sealed test set**:
The held-out part of the dataset used only for a version's final results; every use is recorded in the test log.
_Avoid_: Holdout, eval set (the validation set is separate)

**Agent task set**:
A fixed list of agent requests, each with an automatic check, used to measure the agent.

**Demo gallery**:
A fixed set of example descriptions with their generated patterns, plus examples from fixed random seeds, shown with their measured scores.
_Avoid_: Showcase, samples
