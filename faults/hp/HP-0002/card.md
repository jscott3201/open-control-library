---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HP-0002
name: Defrost cycle anomaly
equipment: hp
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §11, HP-0002"
  - "HVAC FDD Reference v1.0, Remediation Playbooks pp. 169-170"
  - "Barandier 2023"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HP-0001, HP-0003, HP-0007, HP-0008]
playbooks: [heat-pump-faults]
operating_states: "heating mode, as the controller commands it; a stop of the compressor is no gate"
preconditions: "The controller must command heating mode; outside it defrost_status carries no information this rule can read. That is the only state of the unit that the host gates on. It reads the mode that the controller commands, never the reversing valve and never a mode that changes during a defrost, because each defrost would then close the gate. The end of a compressor run belongs to what this rule counts: the host keeps feeding the rule the live values and the counts and the alarm delay run on, because a rule that starts fresh at each run never completes its hour. While the compressor is off a quiet result is NO_EVAL. An alarm that ends only because the compressor stopped is 'not judged since', and cleared only after the rule has been judged without an alarm for 100 min in one run of the compressor; the minutes of several runs do not add up. When the controller leaves heating mode, the rule starts fresh once it commands heating again. The host must make a frame on every 300 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 300 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 300 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. The first frame comes when every input of this rule has a reading made since the rule was started. Until then the verdict is NO_EVAL. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL for the whole rule, its duration and mild-weather branches included, while yWindowValid is false. Clean defrost_status before the rule reads it: every off-to-on that a frame shows is a defrost, so a flag that drops out for a moment counts twice. A slower frame only samples fewer dropouts, and one that lands on a frame still counts. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: at most 5700 s. It is false for the first hour after a start at t = 0, and for up to 6000 s after a start at any other time, one inside the first sample period included (5700 s after a start on a sample instant). A host that frames exactly every 300 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every defrost: no two readings of defrost_status that the rule really used, one after the other, further apart than the shorter of two times (the shortest that one defrost of this unit lasts, and the shortest between two defrosts), which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 5 defrosts an hour of 180 s each stay quiet at frames of 300 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound unit can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it, and the count of dropouts does not hold it. Where the notification of a stop is lost and another one with the same value comes within the delivery delay after the answer, a real stop can go as a dropout, and an alarm can be missed. Keep the delivery delay as short as the site allows. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound unit can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound unit alarm and can hide a real change. Where only the times of answers are cut to steps, a dropout can seem longer, and a real change shorter, by up to one step. A sound unit can then alarm, and a real change can stay hidden. No difference covers either. A stop whose notification is lost can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is surely counted only if it is longer than the set time plus the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. The host cleans the flag by one cleaning rule. It takes out only a drop: on, off, on. A short on (off, on, off) always stays, because a defrost that ends soon after its start is a real start. The host keeps an accepted state, on or off. The first reading after a fresh start is taken as the accepted state, with no wait. While off is accepted, the first reading that shows on stands at once, and on becomes the accepted state. While on is accepted and a reading shows off, the host waits up to a set time from the last reading that showed on. If on returns within the set time, every off reading between goes and becomes on. If not, the first off reading stands, off becomes the accepted state, and the cleaning rule goes on from that reading. A wait that is still open when the readings stop ends in the same way: the first differing reading stands. The set time runs from the last reading that showed the accepted state to the first reading that shows it again, and a dropout is taken out only when that span is at most the set time: a return after exactly the set time is in time. The times are those of the readings, not of the frames. A state that lasts longer than the set time is never taken out, apart from the limits above. Two dropouts with no reading of the accepted state between them count as one span. With polled readings, removal is certain only when the length of the dropout plus twice the longest gap between readings is at most the set time. Where every gap between polled readings is longer than half the set time, nothing is taken out, and an alarm there can come from a flickering signal. Between the two, it depends on where the readings fall: some dropouts go, some stay, and at one site it can be all or none. Where a value counts as read until the next notification, the span runs from the notification that left the accepted state to the one that returned to it. With exact change times a dropout of at most the set time then always goes. After a lost change the span still runs from the last moment at which the accepted state counts as read. Where the notification that left the accepted state was lost, that is the last confirmed reading that showed it. Where only the notification of the return was lost, that is the notification that left the accepted state. A plain debounce is not this cleaning rule: it can take out a real state. A live host gives the rule each cleaned reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the set time plus the delivery delay after that time, for every reading and not only for the doubtful ones, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line and carries the cleaned state at that instant. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the set time plus the delivery delay later on the clock. The test for gaps between readings uses the raw readings, not the cleaned state. The site enters the set time. The starting value of 30 s is ours and not from a source. The set time must be shorter than the shortest time between two defrosts, and it may be raised only where the control of the unit enforces that shortest time. Two defrosts with less than the set time between them are read as one long defrost, and that can be a false alarm. Where a control breaks off a defrost and starts it again within the set time, the rule counts one defrost, and its whole length counts for the duration branch. The notice (below) is the sign of it, once the defrosts before the cleaning are above the limit. The host counts the dropouts that it took out, one for each span and not one for each reading, and shows the number. The host shows a notice while, in the hour that the rule counts (the 3600 s up to the latest 300 s sample instant), the readings that it used hold more than max_defrost_frequency off-to-on changes before the cleaning, and not after it: without the cleaning this count would be above the limit. The notice has no alarm delay and does not change the verdict. It shows wherever an alarm of the rule would count, also while a quiet result is NO_EVAL. It is hidden where an alarm would be NO_EVAL too: while yWindowValid is false, while a host gate is closed, and after a gap between readings that is too long for an alarm, for as long as the alarm is NO_EVAL. The changes before the cleaning are always the changes after it plus the dropouts taken out, each at the time at which on returned. So the host can also get the count before the cleaning by adding, for the same hour, the off-to-on changes after the cleaning and the dropouts taken out. What the host cleans away is not something that the readings have to show. Slow readings can miss defrosts and cannot invent them. An alarm counts only while yWindowValid is true and no two readings that the rule used lie further apart than the smaller of 300 s and the shortest time between two defrosts. While the site has not entered that time, 300 s stands in for it and the alarm still counts. A unit that defrosts again in less than 300 s can then alarm falsely, so enter the time. 300 s is the limit and not a setting: read every 60 s, but the cleaning needs closer readings (above). From the moment the last reading is older than the limit, the verdict is NO_EVAL, an alarm and a quiet result alike, because two defrosts with an unseen time between them look like one long defrost and a defrost is read up to one reading longer. That ends when the host starts the rule fresh, or when the window, the alarm delay and one sample step have passed since the gap ended, 5700 s as shipped. With the time entered, no false alarm of slow readings is known within the limit for defrosts of 5 to 15 min. The second case in which a sound unit can alarm is a flag that is not cleaned: each dropout that stays counts as one more defrost. The third is a flag that shows on for a moment without a defrost: each time counts as a defrost, and there is no cleaning for it. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the smallest of 300 s and the two times during the last 5700 s (Host requirements). defrost_status must be the unit's own defrost-active flag."
points:
  - Defrost_Status
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the combined defrost-anomaly signal has held continuously for 1800 s. More than max_defrost_frequency defrost starts in the trailing hour, counted at 300 s sample instants, a cycle reaching max_defrost_duration, or defrost at mild outdoor temperature can keep that signal true; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 300 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL for the whole rule, its duration and mild-weather branches included, and yFault is uninterpretable
params:
  max_defrost_frequency:
    default: 4
    unit: "1/h"
    description: Defrost cycles per hour above which the cadence counts as excessive. The count is an integer and the comparison strict, so four cycles in an hour read clear and five alarm. It must stay below six, the most starts a 300 s frame can show in an hour
    cxf: freqHigh.t
  max_defrost_duration:
    default: 900.0
    unit: s
    description: "Continuous defrost time at which an ongoing cycle counts as overlong (15 min). It does not alarm yet: on its length alone, a defrost alarms only after 45 unbroken minutes, these 15 and the 30 of the alarm delay"
    cxf: tooLong.delayTime
  defrost_unnecessary_temp:
    default: 7.0
    unit: "°C"
    description: Outdoor temperature above which a coil should not need defrosting at all, so a cycle running here indicts the defrost sensor or board. Adopted from the reference's remediation playbook, not from its tunables table
    cxf: mildOat.t
energy_impact:
  affected_subsystem: HP heating efficiency during defrost
  savings_range: 3-10% heating energy from excessive defrost
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw ≈ defrost_fraction × hp_heating_kw, where defrost_fraction is the share of heating hours spent in defrost above the cadence the coil actually needs"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:e80af9fa2c2bb18c33b5f8bc890b68f9b7a4e594714ff8ae49ae46a3d70bd53e"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:c84ae2ed5f59d27f551050c22b4a3efc"
  mutants: { caught: 6, total: 6 }
---

## Description

Defrost is a heat pump running backwards on purpose: the reversing valve swaps,
the outdoor coil becomes a condenser, and for five to fifteen minutes the unit
cools the outdoors with the heat it owed the building — usually with resistance
heat propping up the supply air so nobody notices. The question is whether the
unit is buying more of those minutes than the coil needs. There are three ways
to buy too many and the reference tests all three: cycling too often, a cycle
that will not terminate, and a cycle initiated where there is no ice to clear.
They share a fault code because they share a service call — somebody opens the
outdoor unit and looks at the coil, the defrost sensor, and the board. None of
it is visible from the space, which is what makes this a metered-energy fault.

## Detection Logic

```
count     = starts of defrost_status in ((k − 12)·300 s, k·300 s],
            held from the sample instant k·300 s to the next

too_often = count > max_defrost_frequency, unless a skip was read
            in the last 3900 s
too_long  = defrost_status held continuously for max_defrost_duration
needless  = defrost_status AND oat > defrost_unnecessary_temp

yFault       = (too_often OR too_long OR needless) sustained continuously for 1800 s
yWindowValid = an hour since start, and no skip read in the last 5700 s
                          (false ⇒ host reports NO_EVAL for the whole rule)
```

Block graph (`graph.cxf.jsonld`):

![HP-0002 block graph](diagram.svg)

The frequency branch is the sampled start counter RTU-0001 uses, at a 300 s
sample period. `startCount`, an `Integers.OnCounter` whose reset is a constant
false, counts every rise of `defrost_status` since start; `startNow` samples
that count at each 300 s instant and the twelve `UnitDelay` stages hold it one
to twelve instants back, so `startInWindow`, the count now less the count
twelve instants ago, is the number of defrost starts in the trailing hour as of
the latest sample instant. It is a difference of two whole counts, exact, and
`freqHigh` compares it as an Integer and strictly, so four cycles an hour read
clear and five alarm. Because a start needs a frame without defrost before a
frame with it, the fastest observable cadence is one start every two frames,
6/h at a 300 s frame.

The guard reads a frame interval that holds two sample instants as a skip, as
RTU-0001's does: such an interval shifts the register once for both, so the
oldest stage is older than an hour and the window can over-count until the gap
has left it. `guardNoSkip` keeps the frequency branch off the `Or` tree until a
window has passed from the next sample, 3900 s from the frame that reads the
skip, and `guardNoSkipHeld` holds `yWindowValid` false for the window, one
sample period and the alarm delay, 5700 s, so a persistence timer that the skip
restarted cannot report clear while the true verdict is an alarm. Those are the
longest times on a host with a frame on every sample instant. The guard gates
only the frequency branch, but `yWindowValid` covers the whole rule: the
duration and mild-weather branches read no count, and still report NO_EVAL with
it. `defrost_overlong` alarms at 2700 s, inside the first hour, and the host
reports that alarm from 3600 s. Per-branch validity is a follow-up the design
note records.

`tooLong` needs no counting: a `TrueDelay` on `defrost_status` matures when one
cycle has run continuously for `max_defrost_duration` and falls the instant the
cycle ends — inclusive at its boundary, where the two threshold comparisons are
strict. The alarm delay comes after it, so a defrost must last 45 unbroken minutes to
alarm on its length alone. Replayed at 0 °C, one of 40 minutes is silent, and so is one of
16 minutes in every hour; one that does not end alarms 45 minutes after it began. A flag
that drops for one frame starts the 45 minutes again, and with a drop every 40 minutes a
defrost that never ends stays silent. This branch and the next time what the rule reads, so
after a slow reading a defrost lasts up to one reading longer in both (Host requirements).

`mildOat` and `needless` are the third branch, and the conjunction
matters: a mild outdoor temperature is not a fault and a defrost cycle is not a
fault; a defrost cycle *at* a mild outdoor temperature is. `persist` applies the
reference's single 30-minute delay once, after the `Or` tree, so the branches
accumulate rather than each having to persist alone.

The sample period (300 s), the twelve stages, the window (3600 s) and the alarm
delay (1800 s) are literals in the graph, not card parameters. A sample period
on its own would silently give a window of twelve times the new period, and the
guard's held delay, `guardNoSkipHeld`, is the window plus the alarm delay,
5400 s: an alarm delay retuned on its own would leave `yWindowValid` true for
the difference while a restarted timer reads clear. A site that needs another
sample period, window or alarm delay asks for a variant of this rule.
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)
asks for the derived parameter that would let one card parameter set both
delays.

## Possible Diagnoses

1. Outdoor coil heavily fouled or iced — the coil genuinely needs the cycles it
   is taking, and the fix is cleaning rather than controls
2. Defrost sensor failure — the one cause that can produce all three branches,
   since it both initiates cycles that are not needed and fails to terminate
   the ones that are. A cycle that ends late alarms on its length only after 45
   unbroken minutes
3. Defrost control board malfunction, including a time-initiated defrost timer
   left at a setting the manufacturer no longer recommends
4. Refrigerant charge issue — low charge lowers coil temperature and brings on
   frost that would not otherwise form, showing here as cadence rather than as
   capacity (HP-0001 is the rule that sees it as capacity)

## Energy Impact

EFFICIENCY_LOSS, PROXY_ESTIMATION. Every defrost cycle costs twice — the heat pulled
back out of the building, plus the supplementary heat brought on to cover the gap —
and the reference puts the excess at 3–10% of heating energy. `waste_kw ≈
defrost_fraction × hp_heating_kw` scales the unit's heating draw by the share of
hours spent in unnecessary defrost. PROXY: the cycle counts are solid, but the share
of them that was unnecessary is an inference. Confidence is MEDIUM because a sound
unit can alarm: a flag that shows on for a moment without a defrost counts as one
(Host requirements). Heating-dominant, worst in the humid part of the season around
0–5 °C where frost forms fastest.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; typically 200–1,500 kg CO₂e/yr from excess defrost energy.
All electric — compressor plus whatever supplementary heat covers the cycle — so the
avoided-emissions basis is the marginal operating emissions rate (MOER). Cold
mornings are both when the fault costs most and when the grid is dirtiest, which
pushes the marginal figure above the average one.

## Deviations

- **`comp_status` is dropped from the points list.** The reference's Required
  Points row lists it but its equation never uses it — all three branches read
  `defrost_status` and `oat`. The operating state is the heating mode that
  the controller commands, whether the compressor runs or not. Operating states
  are declared in frontmatter here rather than binding a point the graph ignores,
  and the host needs the compressor status only to hide a quiet result while the
  compressor is off. Precedent: VAV-0001 drops `zone_airflow`, AHU-0029 drops
  `oat`.
- **`defrost_unnecessary_temp` has no default in the reference's tunables
  table** — the card names it in the equation and then lists only the other
  three. The 7.0 °C shipped here comes from the same document's remediation
  playbooks; the library's `heat-pump-faults` playbook repeats it in Step 1
  "Verify the fault", item 4 "Defrost anomaly"
  (defrost should not be needed above 7 °C / 45 °F).
- **A trailing-hour count read at 300 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so "cycles in the trailing
  hour" is a rolling count, not the tumbling count a host-driven hourly reset
  would give, whose verdict would depend on where the boundary fell. A defrost
  start enters the count at the first sample instant at or after it and leaves
  twelve instants later. On a host that frames faster than 300 s, an onset or a
  clear is therefore reported up to one sample period, less one frame, late.
  RTU-0001, AHU-0004 and FCU-0001 count with the same register and guard,
  written by `tools/sampled_counter.py`.
- **The clock condition replaces `count_scale`** (preconditions). A faster host
  keeps the 300 s resolution and needs no setting, so the silent failure of a
  `count_scale` left at 12.0 on a 60 s tick, which read a fifth of the true
  cadence, is gone, and `count_window` and `count_scale` are retired. The
  counter reads every frame, though, so a host that frames every few seconds
  also counts a flickering flag as defrosts. Replayed with three defrosts an
  hour and a flag that drops out for 10 s in each: at 5 s frames it always
  alarms. At 30 s and 60 s frames it alarms when the dropout lands on a frame,
  as 120 s into each defrost, and not when it falls between two. So clean such a
  flag before the rule reads it. The rule formerly accepted any regular tick
  under 450 s with `count_scale` retuned; a host on a regular tick between 300
  and 450 s now skips often enough to read NO_EVAL most of the time, and in a
  100-hour run one at 325 s or slower never reads valid. A slower host or a
  dropped frame skips a sample instant, and the count can over-count until the
  gap has left the register, so a skip can raise a false alarm. A clear verdict
  is no proof either, because the gap can hide defrosts (Host requirements). The
  guard reads the skip, withholds the alarm and reports NO_EVAL for 5700 s. A
  host that frames exactly every 300 s with timestamps that jitter across the
  sample instants reads a skip on every other frame and NO_EVAL for good: it
  fails safe, and `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/HP-0002/witnesses/` run the rule at 60 s, 306 s and 600 s frames,
  and replay one and two dropped frames, a gap, a start lost in a dropped frame,
  a restart, jitter and float noise.
- **Readings set the floor, not the graph.** A defrost shorter than the time
  between two readings can be missed, and the graph cannot see that. With
  readings 300 s apart against a 5–10 minute cycle the margin is thin, so a host
  that can read every 60 s should do it, which needs no setting. Host
  requirements has the condition for a quiet result and for an alarm.
- **Slow readings can also raise the duration and the mild-weather branch.** The
  rules that only count can lose events to them or count them late. Here a time
  without defrost that no reading shows also joins two sound defrosts into one
  long one, and a defrost is read up to one reading longer, because the rule
  goes on with the last reading. So every alarm has one limit, which is shorter
  than the alarm delay: 300 s, or the shortest time between two defrosts where
  that is shorter (Host requirements). The 300 s are the library's own.
- **The start-up NO_EVAL is a bound.** A start at t = 0 reads valid from
  3600 s. A start at any other time reads a skip: on a sample instant at its
  first frame; between two instants at its first frame and again at the first
  frame after the next instant, because `guardIndexPrev` holds its start value
  until then; inside the first sample period at that later frame only, so it is
  a start at another time, not at 0. `yWindowValid` then turns true the window
  and the alarm delay, 5400 s, after the first sample that reads no skip: 5700 s
  after a start on a sample instant and 6000 s after one between two or inside
  the first sample period, on a host with a frame on every sample instant
  (`replay-restart`, `replay-jitter_half_tick`).
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the defrost starts
  since start and never extrapolates a rate: a first start at 300 s reads one.
  The rule's earlier moving-average counter divided by elapsed time and read
  that start as 12/h, and it relied on the host's first-hour NO_EVAL to hide the
  extrapolated rate; `yWindowValid` now carries that NO_EVAL. No scenario's
  verdict moved with the counter.
- **The duration branch is inclusive at its boundary, where the reference is
  strict.** The reference writes `defrost_duration > max_defrost_duration`, but
  `Logical.TrueDelay` asserts when accumulated true-time *reaches* `delayTime`,
  so the realized test is `≥`. Observable resolution is one frame either way,
  and the timer restarts from the next rising edge rather than resuming.
- **Strict `>` on the other two thresholds.** The frequency comparison is on an
  Integer, exact at the boundary: exactly 4 cycles an hour reads clear and 5
  alarms. CDL Reals has no `GreaterEqual`, so a cycle at exactly 7.0 °C does not
  count as needless, a measure-zero boundary on a real-valued signal.
- **The third branch cannot reach a verdict on its own at the reference's
  defaults**, with readings close together, and that is arithmetic rather than a
  wiring choice. `needless` is true only while a cycle runs, the single alarm
  delay is 30 minutes, and a normal defrost is 5–15, so a cycle long enough to
  fill the persistence window has already tripped the duration branch. What the
  branch contributes is timing — it starts the clock at the beginning of a
  mild-weather cycle, landing the alarm 900 s sooner — which is why repeated
  mild-weather defrosting is reported through the frequency branch instead.
  Calling unnecessary defrost on its own evidence needs an alarm delay below a
  typical cycle length, at the cost of twitchier other branches, and the delay
  is now a literal, so that is a variant of this rule. After a slow reading that
  timing can decide: at 10 °C a sound 10-minute defrost alarms after 30 minutes
  when the next reading comes 25 minutes after the last one that showed it. The
  duration branch would need 45. The limit for an alarm excludes that gap (Host
  requirements).
- **One alarm delay on the disjunction, not three.** The reference states a
  single 30-minute delay for the card and this rule applies it once, after the
  `Or` tree, so a cycle that is both overlong and needless does not need each
  branch to persist separately — only their union.
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so a
  unit already in defrost at load is not a start (`defrost_overlong`). The
  rule's earlier `Logical.Edge`, whose `pre_u_start` gave a spurious start at
  load, is gone with the moving average.
- **The alarm delay is fixed at 1800 s.** The card offered it as the parameter
  `alarm_delay`; here it is a literal, for the reason under Detection Logic, and
  a site that retunes it asks for a variant.
- `delayOnInit = true` on `persist` and `tooLong` (CDL default `false`), the
  library's standing choice, and both matter here. On `tooLong` a defrost
  already running at load is timed from the controller start rather than
  assumed to have run forever: at `false` `defrost_overlong` would alarm at
  1800 s instead of 2700 s. On `persist` a unit already in defrost at a mild
  outdoor temperature at load waits out the full 30 minutes: at `false`
  `mild_oat_advances_the_alarm` would alarm on the first frame. The count cannot
  reach `persist` at load, since it is zero on the first frame.
  `guardFull.delayOnInit = true` matters too: at `false` its constant-true input
  would pass on frame 0 and the window would read full when it was empty.
  `guardNoSkip` and `guardNoSkipHeld` keep the class default `false`, the
  exception SCHEMA.md states for the guard's no-skip delays: their input is the
  absence of a skip, which a start at t = 0 has from its first frame and a
  start at any other time reads as a skip. At `true` they would hold the
  frequency branch back for the first hour and keep `yWindowValid` false for
  the first 5400 s.
- Operating state (heating mode) is declared in frontmatter for host enforcement
  rather than encoded in the block graph. Severity 3 and `method: rule` are the
  reference's chapter 11 card; its §5.8.4 index carries no severity column.
- The reference publishes no test vectors. Every scenario in `vectors.json` is
  authored from the equation, and each window agrees with a model of the rule as
  this card states it, written apart from the engine, and with a replay of the
  graph at the pinned engine. The start-versus-completion scenario waits for the
  counting window to fill, so its timing follows directly from the starts in
  each trailing hour.
- `seven_starts_alarm_for_one_tick` asserts the exact expiry ticks of
  `guardFull` at 3600 s and of `persist` at 8400 s, and
  `defrost_released_one_tick_later` that of `persist` at 2700 s.

## Notes

The three branches point at different service work even though they share a
playbook. Cadence with normal-length cycles is a coil or a charge problem; a
cycle that will not terminate is the defrost sensor or the board, and the branch
most likely to be a single failed part, but it shows here only from 45 minutes on;
cycles at mild outdoor temperatures are almost always the sensor reading low. Step 3 "On-site service",
item 3 "Defrost anomaly", of the
[heat-pump-faults](../../../playbooks/heat-pump-faults.md) playbook covers those checks. Its resolution test
(Step 4 "Confirm resolution", item 3 "Defrost") is deliberately stricter than this alarm — under
4 cycles/h *and* under 10 minutes each over 48 h, so a unit with four evenly spaced 14-minute cycles per hour in cold weather
is within the count and duration limits but spends 56 of every 60 minutes
in defrost. Check HP-0001 on the same unit before ordering a
coil cleaning: low charge frosts a coil sooner, and if both rules fire the
charge is the more likely root cause and the cheaper one to verify.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay only).

**Readings close enough to see every defrost.** The site enters the shortest time that one defrost
of this unit lasts and the shortest time between the end of one and the start of the next. Take the
time between two from the setting of the defrost board or of the controller. A unit that defrosts on
demand has no such setting, so measure the time there, on a day with heavy frost. Measure how long
the shortest defrost lasts, on a day with little frost. The longest defrost that is set says nothing
about it, because a clear coil ends a defrost sooner. Measure with readings 10 s apart or closer,
and take off one of those intervals for the error of the measurement. What counts is the longest
time between two readings of `defrost_status` that the rule really used, one after the other. It
must be no longer than the smallest of 300 s and the two times. It is not the interval that is set:
a poll that is late or lost makes it longer. A defrost that ends sooner than the time that the site
entered can still be missed.

**A frame on every sample instant, and one for each reading** (the clock condition). The sample
instants are the whole multiples of 300 s of the time that the frames carry. On each of them the
host makes a frame with the last reading of every input of this rule at or before it. A host whose
frame times count from a zero that is not a whole number of 300 s away has other sample instants and
can reach another verdict. The host also makes a frame for each reading of any input of this rule,
with the time of that reading and the last reading of every other input. Where a reading falls on a
sample instant, that is one frame. It makes no other frame: one that only repeats the last reading
can end a delay between two readings and change the verdict. A host that needs frames closer
together reads the value again, and that is a reading. A host that makes one set of frames for all
its rules gives this rule only those that belong to it: a frame for a sample instant of another
rule, or for a reading that this rule does not take, only repeats the last reading here. The rule
counts at the sample instants. A host without a frame there gives it a later reading instead, and so
counts a defrost between the instant and that reading one sample too early. In replay with the same
readings, the rule alarmed on a host with these frames and not on one without them, and in another
case the other way round. A frame made only for the instant is not a new reading, so it does not
shorten a gap between readings. The duty to make a frame on every sample instant ends for this rule
with its next counter, planned for release 0.8.0, which has no sample period ([event counters
v2](../../../docs/design/event-counters-v2.md)).

**A value that arrives only on a change** (change of value) counts as read until the next
notification, also for the limits on the gap between two readings below. That holds only while the
host confirms that the subscription works. For this it reads the value again at a regular interval,
no longer than the limit on that gap which the verdict needs. With a longer interval the
notifications of two changes can both be lost, and the next re-read still agrees. If a re-read
differs from the held value and no notification explains it (below), a change was lost at an unknown
time. The time since the last confirmed reading (the last notification, or the last re-read that
agreed) is then a gap between two readings. A re-read without an answer confirms nothing. The
subscription must report every change, with no minimum interval that swallows one. Otherwise each
notification and each re-read is one reading, like a polled one. A state that is shorter than the
device's own scan stays invisible in every case.

**The first reading of such a value.** At a start the host subscribes first and reads the value
afterwards, so that no change is lost between the two. That read is the first reading. It is the
accepted state with no wait, like the first polled value. Until the read has an answer there is no
reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered
read is not used. One with the same or a later time counts after that read, also when it arrives
before the answer.

**An answer without a time.** Where the device gives the answer of a read no time, and a
notification arrived after the host asked, the notification stands, because the answer can be the
older value. If the host's stamp for that answer is not earlier than such notifications, the answer
takes the time of the first of them that reports the same value, and comes before it. If none of
them reports its value, it takes the time of the first of them all. It is then a sign of a lost
change, unless it shows the value held before them or a later notification explains it (below).
Where a notification with a time before the question arrives after it, such an answer goes before
that notification too, unless a later one reports its value. Where it goes before that notification,
the value of the notification stands until the next re-read, also where the answer is the newer one.

**A re-read without an answer, a late notification and a repeated one.** After a re-read without an
answer the held value counts as read only up to the last confirmed reading. The gap runs from there,
and not from that re-read, to the next reading. The time of such a re-read is the time at which the
host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time
that the answer carries is treated like one without an answer. Where the device also sends the value
to the host on a change, the delay of an answer without a time of its own runs from the time at
which the host asked, for the first read too. For a value that the host only polls, the host's stamp
is the time of the reading. A re-read without an answer that has the same time as a notification
acts on the value before the notification, whichever of the two arrived first. A notification that
arrives longer than the delivery delay after its own time is not used. It is a lost change, so the
time since the last confirmed reading is a gap. The value that the host held at the time of that
notification is known to be old. It does not count as read after the last confirmed reading, until
the host has read the value again, which it does at once. A notification that repeats the held value
counts as one more reading. It can mean a lost change, and it is also what a device sends when a
subscription is renewed. The host counts such notifications and shows the number.

**Two readings with one time.** The one that arrived later stands. A read and a notification with
the same time are the exception: the host takes the read first and then the notification, whichever
of the two arrived first, because the notification reports a change. A read that shows what such a
notification reports is no sign of a lost change: the notification explains the answer. The host
counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole
dropout or a whole state. The host then does not see it, and the count of dropouts does not hold it.

**An answer that comes before its notification.** A later notification that reports what the read
shows explains the answer too. For an answer with a time of its own, the notification only has to be
later than that time; for one without, it must have arrived after the host asked. In both cases it
arrives no later than the delivery delay after the time of the answer (the host's stamp, where the
answer has no time). A notification explains an answer only if no notification that reports the
value held before the answer lies between the two, also one that arrived too late to be used. A
newer re-read that shows the value held before the answer, and lies between the two, blocks the
explanation too, unless a notification of that value that is used comes after the one that explains
the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it
has no time). A re-read is newer if its own time is later than that of the answer, or if the host
asked it after the answer arrived. Whether it blocks, the host knows when the delay after that
re-read is over. An answer without a time lies where the host put it (above). Where a notification
explains the answer, the old value counts as read up to where the answer lies, the answer is the
reading that shows the change, and the notification is one more reading. Where none does, the answer
is a sign of a lost change. A live host knows that only when the delivery delay after the answer is
over, and does not call the answer a lost change before. The frame for the time of the answer goes
out no sooner than that. Where the answer went before an earlier notification, the frame for that
time can be out already, and it stays. Where the notification of a stop is lost and another one with
the same value comes within the delivery delay after the answer, a real stop can go as a dropout,
and an alarm can be missed. Keep the delivery delay as short as the site allows.

**When the host renews the subscription.** After an answer that differs from the held value, the
host does not renew the subscription until the delivery delay after the arrival of that answer is
over. The device answers a renewal with a notification of its value, and one that comes before that
can explain an answer for which the notification of the change was lost. Each answer that differs
starts the wait again, so a renewal can go out later than one delivery delay after it was planned.
The notification that answers a periodic renewal and the answer to a read can arrive in the wrong
order, and a sound unit can then be counted high, also when the host waits and nothing is lost. The
host renews no more often than the subscription needs.

**Times of device clocks.** Where the site has confirmed that answers and notifications both carry
the time of a device clock, that a notification of a change carries the time at which the value
changed, and by how much these clocks can differ at most, a notification whose time is later than
that of the answer by more than this difference explains nothing. The host's own stamp is never such
a time. The time of an answer has to be the time at which the device read the value. If it can be
earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to
hold for every notification that can report a change, also for one that the device sends for a
renewal, where no other one reports the change. Without it such a notification can explain the
answer. Where the clock of the notifications runs behind that of the answers, or the time of a
notification is cut or rounded down, also by rounding to the nearest step, the readings can come
into a wrong order, and a sound unit can alarm, whatever difference the site confirms. An answer
whose time is later than the moment at which the device read the value, also by rounding up, can
make a sound unit alarm and can hide a real change. Where only the times of answers are cut to
steps, a dropout can seem longer, and a real change shorter, by up to one step. A sound unit can
then alarm, and a real change can stay hidden. No difference covers either.

**What can stay hidden.** A stop whose notification is lost can stay hidden also where the host
renewed the subscription shortly before the answer, where the device repeats the value by itself and
the host stamps the notifications, even if the host never renews, and where only the notification of
a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is
surely counted only if it is longer than the set time plus the delivery delay.

**The site enters the longest delivery delay,** from the time of a reading to its arrival at the
host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends
the host the value on a change and gives the answer of a read no time. There it must cover the round
trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a
change, it must also cover how much later than the time of an answer the notification of the same
change can arrive, whether the answer has a time of its own or the host's stamp. A reading that
arrives longer than this delay after its own time is not used, because the frame that needs it can
be gone. It counts as missing in the test for gaps between readings. The host counts such readings
and shows the number.

**Read every 60 s.** 300 s is the limit for this rule and not a setting. A host that reads every
300 s passes it with the first late reading, and one that reads every 180 s with the first lost one.
With polls every 60 s and a set time of 30 s the cleaning takes nothing out, so a flag that flickers
needs closer readings (below). Where the cleaning matters on a site, let the readings be at most
10 s apart, or let the value arrive on a change.

**Cleaning comes first.** The host takes out a flag that drops out for a moment before the rule
reads `defrost_status` (preconditions). What it takes out is not something that the readings have to
show, and it does not count for the two times. A real state that is taken out by mistake is lost
like one that was never read.

The host follows one cleaning rule, and takes out only a drop: on, off, on. A short on (off, on,
off) always stays, because a defrost that ends soon after its start is a real start. In replay with
8 starts an hour, every second one ending after 10 s, a cleaning that also took out the short on hid
the fault in all 40 runs with readings 5 s apart. The cleaning rule below hid it in none. A plain
debounce is not this cleaning rule either: it can take out a real state.

- **What goes.** The host keeps an accepted state, on or off. While on is accepted and a reading
  shows off, the host waits up to the set time from the last reading that showed on. If on returns
  in this span, every off reading between goes and becomes on. The span runs to the first reading
  that shows the accepted state again and is at most the set time, so a return after exactly the set
  time is in time. The times are those of the readings, not of the frames.
- **What stays.** If on does not return in time, the first off reading stands, off becomes the
  accepted state, and the cleaning rule goes on from that reading. While off is accepted, the first
  reading that shows on stands at once. A state that lasts longer than the set time always stays,
  apart from the limits above. In replay with a set time of 30 s, no off time of 31, 35, 45 or 60 s
  was taken out, with readings from 5 s to 60 s apart.
- **When a dropout is sure to go.** With polled readings its length plus twice the longest gap
  between readings must be at most the set time. With a set time of 30 s, a dropout of 10 s needs
  readings never more than 10 s apart, and one of 20 s needs readings never more than 5 s apart.
  Longer dropouts need closer readings. Two dropouts close together, with no reading of the accepted
  state between them, count as one longer span.
- **When nothing goes.** Where every gap between polled readings is longer than half the set time,
  15 s with a set time of 30 s, nothing is taken out, however short the dropout is. An alarm there
  can come from a flickering signal. Between the two, it depends on where the readings fall: some
  dropouts go, some stay, and at one site it can be all or none. One long gap does not switch the
  cleaning off: with readings at 0, 13 and 30 s the longest gap is 17 s, and a dropout that only the
  second one shows still goes.
- **With notifications.** Where a value counts as read until the next notification (above), the span
  runs from the notification that left the accepted state to the one that returned to it. With exact
  change times a dropout of at most the set time always goes, and a longer state never does. After a
  lost change the span still runs from the last moment at which the accepted state counts as read.
  Where the notification that left the accepted state was lost, that is the last confirmed reading
  that showed it. Where only the notification of the return was lost, that is the notification that
  left the accepted state.
- **In replay** with 3 defrosts an hour, a dropout of 10 s in each and a set time of 30 s, this
  fault rule alarmed in all 40 runs with readings 5 s apart before the cleaning. After it, it never
  alarmed with readings exactly 5, 10 and 14 s apart. With 15 s, give or take 1 s, it alarmed in 24
  of 40. With 16, 20, 29, 30, 31 and 60 s nothing was taken out, and it alarmed in 25, 20, 0, 13, 15
  and 7 of 40.
- **The site enters the set time.** The starting value is 30 s. It is ours and not from a source.
  The set time must be shorter than the shortest time between two defrosts. A site with slower
  readings may raise it up to less than that, but only where the control of the unit enforces that
  shortest time. Two defrosts with less than the set time between them are read as one long defrost,
  and that can be a false alarm. Where a control breaks off a defrost and starts it again within the
  set time, the rule counts one defrost, and its whole length counts for the duration branch. The
  notice (below) is the sign of it, once the defrosts before the cleaning are above the limit. A
  site that reads every 60 s needs more than 120 s to be sure, so for most units the honest answer
  there is no cleaning, and an alarm can be flicker.
- **The host counts the dropouts that it took out,** one for each span and not one for each reading,
  and shows the number. Many dropouts are worth a look at the signal itself. A low number does not
  rule flicker out where the readings are too far apart.
- **The notice.** The host shows a notice while, in the hour that the rule counts (the 3600 s up to
  the latest 300 s sample instant), the readings that it used hold more than `max_defrost_frequency`
  off-to-on changes before the cleaning, and not after it: without the cleaning this count would be
  above the limit. The notice has no alarm delay and does not change the verdict. It shows wherever
  an alarm of the rule would count, also while a quiet result is NO_EVAL. It is hidden where an
  alarm would be NO_EVAL too: while `yWindowValid` is false, while a host gate is closed, and after
  a gap between readings that is too long for an alarm, for as long as the alarm is NO_EVAL. The
  changes before the cleaning are always the changes after it plus the dropouts taken out, each at
  the time at which on returned. So the host can also get the count before the cleaning by adding,
  for the same hour, the off-to-on changes after the cleaning and the dropouts taken out.

**A live host runs behind by the set time plus the delivery delay.** It gives the rule each cleaned
reading in a frame that carries the time of that reading, not the time when it is delivered. The
frame for a time always goes out the set time plus the delivery delay after that time, for every
reading and not only for the doubtful ones. By then every reading that decides it has arrived or is
not used. The frames made only for a sample instant follow that same delayed time line and carry the
cleaned state at that instant. What the host learns after a frame has gone out, such as a late
notification, does not change that frame. It does count for the frames that go out after it. A lost
change that the host learns of late still makes a gap in the test for gaps between readings, and can
turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the
readings that the host used, if the replay follows the clock condition too and leaves out what the
host did not know yet when a frame went out. So both count the same, and an alarm comes the set time
plus the delivery delay later on the clock. With the time of delivery in the frames, every change
moves against the 300 s steps of the count, and the verdict can differ. In replay 5 starts within
1510 s gave no alarm, and with times 30 s later they gave one. The test for gaps between readings
uses the raw readings, not the cleaned state.

**The whole rule runs on that delayed time line,** with its other inputs, its waits and every host
gate. A gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is
delivered then.

**The limit for the cleaning** comes from the set time. With polled readings a dropout is sure to go
only when its length plus twice the longest gap between readings is at most the set time, and
nothing goes where every gap is longer than half of it, 15 s with a set time of 30 s. Readings that
are close enough for a quiet result can be too far apart for the cleaning, and an alarm can then be
flicker.

Slow readings can miss defrosts and cannot invent them, but they can lengthen one by up to one
reading:

- **An alarm counts** only while `yWindowValid` is true and no two readings that the rule used lie
  further apart than the smaller of 300 s and the shortest time between two defrosts. This one limit
  holds for every alarm of the rule.
- **The defrosts of an alarm are real, apart from dropouts that were not taken out (above) and a
  flag that shows on for a moment without a defrost (below),** but the hour can be up to one reading
  longer, so a unit right at its limit can alarm one defrost early. With readings up to 60 s apart
  the hour is up to 3,660 s, otherwise one hour plus the longest time between two readings that the
  rule used. With the time between two defrosts entered, slow readings within the limit cannot do
  that to a sound unit with defrosts of 5 to 15 min. To keep the count above 4 for the alarm delay
  of 1800 s, a defrost would have to start in each of seven 300 s steps in a row, and such a unit
  has at most 4 in an hour.
- **Enter the shortest time between two defrosts.** While the site has not entered it, 300 s stands
  in for it and the alarm still counts. That gives a false alarm on a unit that defrosts again in
  less than 300 s, because the readings can miss the time between two defrosts, which then look like
  one long defrost. In replay sound units with 100 to 290 s between two defrosts alarmed so with
  readings up to 300 s apart, and not with readings no further apart than that time.
- **A flag that is not cleaned is the second case in which a sound unit can alarm,** beside the time
  that is not entered. Each dropout that stays counts as one more defrost. Where the readings are
  too far apart for the cleaning (above), an alarm can be flicker.
- **A flag that shows on for a moment without a defrost is the third case.** Each time counts as a
  defrost, and there is no cleaning for it: a short on always stays.
- **A defrost can be read up to one reading longer,** because the rule goes on with the last
  reading. That can raise the duration branch or the mild-weather branch, but within the limit one
  sound defrost cannot alarm: 900 s of defrost, less than 300 s to the next reading and at most
  300 s of age stay below 1500 s, and an alarm needs 1800 s. Beyond the limit, in replay at 10 °C
  outdoors, one sound defrost of 10 min alarmed when the next reading came 1500 s after the last one
  that showed it.
- **After a longer gap the verdict is NO_EVAL, an alarm and a quiet result alike.** This happens
  because the host goes on framing with the last reading, and `yWindowValid` stays true.
- **This NO_EVAL begins** when the last reading is older than the smaller of 300 s and the shortest
  time between two defrosts. **It ends** when the host starts the rule fresh, or when the window,
  the alarm delay and one sample step have passed since the pause ended: 3600 + 1800 + 300 = 5700 s
  as shipped.
- **A variant with another alarm delay** puts that delay into the sum above. With a delay of 1500 s
  or less it needs a check of its own, because one sound defrost can then be read long enough to
  alarm.
- **A quiet result is NO_EVAL** while the readings are further apart than the smallest of 300 s and
  the two times, and while the site has not entered the two times.
- **A quiet result stays NO_EVAL after the last gap that was too long,** until the lost defrosts can
  no longer hide an alarm. That is the same sum, 5700 s as shipped, from the frame that ends the
  gap, as after a skipped sample. Alarms are NO_EVAL for the same time after a gap above their
  limit. So one lost reading can cost 95 minutes of quiet results.

The graph counts at 300 s sample instants with faster frames too, so they need no other setting.
Replayed over 12 h with 12 different offsets between the defrosts and the frames, with a fresh
reading in each frame, on assumed units:

| Unit | Frames of 300 s | 180 s | 60 s |
|---|---|---|---|
| 5 defrosts an hour of 180 s, 540 s between two | quiet in all 12 | alarm | alarm |
| 5 defrosts an hour of 300 s, 420 s between two | alarm | alarm | alarm |

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.
