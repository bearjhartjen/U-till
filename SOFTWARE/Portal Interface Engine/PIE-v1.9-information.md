## Lamoka1/2 — PIE Version V1.9

The **Lamoka1/2 PIE Version V1.9** is the first Portal Interface Engine release that runs
on the main Lamoka1/2 board. It has two personalities, switched automatically by the
measured input rail: on USB 5 V alone (rail ~0 V) it is the V1.8 toy set on five LEDs
(Status, Fireplace, Lightsaber, Rainbow, Settings); with a battery on the rail
(>=10 V) the toy modes are replaced by the Inverter portal and the home menu becomes
Status, Inverter, Settings. The H-bridge power stage only exists in inverter mode:
the LM5122 boost is left to run in hardware, while the RP2354A generates the four
gate-driver PWM signals, reads the ADS7128 monitor chain, and runs the inverter's
control and protection loops. V1.9 is **not** DEV-Brain firmware and does not run
unmodified on the Lamoka1-DEV-Brain.

**Hardware match (October 29 2026 turnkey):** This release is aligned to the
PCBWay turnkey fabrication files and BOM dated 2026-10-29. The principal
correction versus earlier V1.9 drafts is the input-current scaling: the board
fits an INA240A2DR (50 V/V) across a 2 mΩ shunt, so the conversion is
0.100 V/A. Earlier drafts that assumed the A1 grade (0.04 V/A) are incorrect
for the manufactured hardware and would report 2.5× the true battery current.

The firmware is written in Arduino C++ using the **FastLED** library for LED output,
the Raspberry Pi Pico SDK (`hardware/pwm`, `hardware/adc`, `hardware/watchdog`) for the
power stage, `Wire` for the ADS7128, and `pico/bootrom.h` for `reset_usb_boot()`.

### Hardware Interface

V1.9 is written for the main Lamoka1/2 board (per `HARDWARE/COMPONENTS.md`, MCU is the
RP2354A made by Raspberry Pi):

* **GPIO 11** — WS2812B LED data (D1–D5, five LEDs)
* **GPIO 0** — User button (B3F-4055), `INPUT_PULLUP`
* **GPIO 8 / 9** — I²C0 SDA/SCL to the ADS7128 monitor (U10), 400 kHz
* **GPIO 26** — `TEMP_CTRL`, TMP235 output (control-section temperature)
* **GPIO 27** — `TEMP_INV`, TMP235 output (inversion-section temperature)
* **GPIO 1–4** — Gate-driver inputs to the UCC27735 (Q3–Q6 H-bridge)
* **GPIO 5, 28, 29** — unconnected; must not be driven

The firmware controls **5 WS2812B LEDs** as a single FastLED array in **GRB** colour
order. FastLED dithering is deliberately disabled.

> [!NOTE]
> This is main-board firmware. `NUM_LEDS` is `5`, matching the Lamoka1/2 (D1–D5).
> The DEV-Brain fits ten LEDs and wires GPIO 5/26–29 differently, so this sketch does
> not run on the DEV-Brain unmodified. See `SOFTWARE/README.md` for the pin-by-pin
> comparison.

The default operating values are:

* **Brightness:** 6
* **Speed:** 100
* **Frame interval:** 16 ms
* **Menu timeout:** 16 seconds for the timed menus (the Inverter portal is not timed)
* **Minimum brightness:** 6

### One-Button Interface

The entire user interface is controlled through the single button on GPIO 0, using
`INPUT_PULLUP`. V1.9 uses the proven V1.8 two-gesture model; one physical press
can never produce both events:

* **Tap** — a short press, 30 ms up to just under 500 ms, emitted once after a
  debounced release
* **Hold** — 500 ms or longer, emitted once at the 500 ms threshold (or on
  release if the threshold was crossed during the release debounce)

Button input has a **25 ms debounce period**. A button held during power-up or
during wake from shutdown is ignored until it is released, so it cannot create a
phantom menu or hold event. There is no double-tap, long-hold or very-long-hold
gesture anywhere in the firmware.

### User Interface State Machine

V1.9 is organised around eight UI states:

* **Mode** — the active lighting mode (Status, or the 5V-only Fireplace,
  Lightsaber and Rainbow)
* **Main Menu**
* **Settings Menu**
* **Brightness**
* **Speed**
* **Info**
* **Inverter** (new in V1.9 — the power-stage portal)
* **Sleep**

The settings menu remembers its cursor position, so returning to Settings does
not reset the cursor.

### Main Menu

The main menu depends on the power mode.

Inverter mode (battery on the rail) has three positions, each with its own
colour in D1–D3 order:

1. **Status** — blue
2. **Inverter** — purple
3. **Settings** — yellow-orange

5V mode (USB power alone) has five positions in V1.8 colours:

1. **Status**
2. **Fireplace**
3. **Lightsaber**
4. **Rainbow**
5. **Settings**

Positions 0–3 use the cactus-green menu colour and Settings is blue.
The selected position is displayed in steady **hot pink** — no pulse, no hue
variation. (The DEV-Brain cursor was seen drifting toward near-white, which
reads as a system bug; on this board selection must never look like a fault.)
**Tap moves forward, hold selects.** The three-item inverter menu uses D1–D3
only; D4/D5 stay dark. The five-item 5V menu fills all five LEDs. The six-item
Settings menu uses a sliding window so the hot-pink cursor is always visible
on the five LEDs.

### Default Status Mode

The default idle display is a **blue bouncing ball** moving across the five LEDs,
with two trailing LEDs for a short blue trail. The movement rate is affected by the
global speed setting. Status mode is selected automatically at startup and on return
from shutdown or a menu timeout. A **tap in Status opens the home menu** (Status
has no effect of its own); a hold opens it from any mode.

### Inverter Portal (new in V1.9)

The **Inverter** home item is the power-stage portal. It shows the inverter state on
the five LEDs and is the only place the bridge can be armed or disarmed:

* **Faulted** — pulsing red (all five LEDs).
* **No sensors** (ADS7128 not responding) — amber dot on LED 0.
* **Disarmed** — dim blue standby dot on LED 0.
* **Waiting for bus** (armed, 21.75 V bus not yet valid) — amber pulse on LED 0.
* **Starting** (soft-start ramp) — green bar growing left to right with the
  **estimated output**, not the bus (the LM5122 has already brought the bus up).
* **Running** — green bar whose height tracks the output regulation (0–120 V RMS).
* **Armed, input rail invalid** — dim amber on LED 0.

Gestures in the Inverter portal:

* **Hold** — if a fault is latched, clear it (over-faults are refused); otherwise
  arm (sensors required, inverter mode only) or disarm.
* **Tap** — leave the portal and return to the home menu. Leaving always disarms
  the bridge first, so there is no way to walk away from a live bridge.

The portal is deliberately **not a timed menu**. It does not inherit the 16 s
menu timeout, so an armed inverter keeps running while the portal is displayed.
This is why leaving is an explicit tap (which disarms) rather than a timeout.

The bridge is **never energised without an explicit arm action**. A valid voltage
reading is not treated as permission to switch. Idle means disarmed: leaving the
portal, sleep mode and BOOTSEL entry all disarm the bridge before acting; the
menu timeout applies only to the timed menus, which are entered with the bridge
already disarmed. The only exception is a latched fault, where the state stays
`FAULT` until it is cleared or the MCU is reset.

### Power modes (5V vs inverter)

The board has two personalities, switched automatically by the measured input
rail. USB 5 V alone runs the MCU, the LEDs and the ADS7128, but the rail reads
~0 V: that is **5V mode** (Status, Fireplace, Lightsaber, Rainbow, Settings —
the V1.8 toy set in V1.8 colours). A battery on the rail flips the board into
**inverter mode** (Status blue, Inverter purple, Settings amber), where the toy
modes are replaced by the Inverter portal.

The flip has hysteresis. Entering inverter mode needs 10.0 V or more on a fresh
AIN0 sample. Leaving it needs AIN0 below 9.0 V, or no AIN0 reading for 0.5 s
(`RAIL_MODE_STALE_US`). The 0.5 s bound is looser than the 50 ms sensor limit on
purpose: a loop stall such as a shutdown pass, a menu transition or an ADS7128
probe cannot flip the mode. At boot, before the first sweep, the board is in 5V
mode, which is the safe side. Either flip disarms the bridge and returns to idle,
because the home menu has a different item count per mode and no cursor survives
it. A flip while asleep changes the mode but does not wake the board.

A battery removed or drained below 9.0 V is not a fault: the bridge disarms and
nothing latches, so re-inserting the battery needs no fault clear. A sag that
stays between 9.0 V and 10.8 V while armed latches an input-rail fault after
30 ms; clear it from the Inverter portal.

Arming is refused in 5V mode (`ARM refused: no battery (5V mode)`); the
Inverter portal is unreachable there. The one-second serial report carries
`MODE=5V` or `MODE=INV`.

### Lighting modes (5V mode only)

Fireplace, Lightsaber and Rainbow behave as in V1.8, scaled to five LEDs:
a 5-element heat model with flares, a hue-guaranteed-different blade with its
patterns, and `fill_rainbow()` with ten tap-cycled speeds. They are only offered
while no battery is on the input rail; a battery replaces them with the Inverter
portal. As in V1.8, the fire's source stays off the top LED, which is reserved
for sparks: the source and the fire's targets both stay on LEDs 1-3. The saber
now uses all five LEDs including the tip.

### Games

There are none anywhere in V1.9: no Fireball game, no Games menu. (V1.8 on the
DEV-Brain keeps them.)

### Settings Menu

Six positions: Back, Brightness, Speed, Info, BOOTSEL, Shutdown — same as V1.8.

### Brightness Control

Ten predefined levels: `6, 12, 20, 30, 42, 56, 72, 88, 106, 125`. The current level
is shown as a 5-LED bar (two levels per LED: hot pink up to the selected level,
cactus green above). **Tap moves up through the ten levels (wrapping from 9 back
to 0); hold returns to Settings.** Hard minimum brightness of **6**.

### Speed Control

Ten predefined values: `40, 55, 70, 85, 100, 120, 145, 170, 200, 240`, shown on the
same 5-LED bar. **Tap moves up (wrapping); hold returns to Settings.**

### Information Screen

Three pages (all-LED cactus with LED 0 hot pink; an animated count of lit LEDs based
on the seconds counter; all-LED cactus). **Tap advances; hold returns** to the
Settings menu. It does not clear a fault — that is done from the Inverter portal.

### Entropy and Randomness

V1.9 uses the RP2354A's hardware TRNG (`get_rand_64()`); the TMP235 analog
channels are temperature sensors, not entropy sources. An `EntropyService`
mixes the hardware value with `micros()` (300 mixing operations at init) and
provides 32-bit, 8-bit, ranged and boolean values.

Entropy stays in the 5V lighting modes only — fireplace flames, lightsaber
hue and flicker, rainbow start hue. The service is updated every loop in 5V
mode and deliberately **not updated in inverter mode**, where nothing consumes
it and the loop has a 20 kHz bridge and a millisecond-scale ADC sweep to
service. It never touches selection (the cursor is a fixed hot pink) and never
touches the power stage: no protection threshold, trip, measurement or
modulation value reads the entropy service.

### Menu Timeout

**16 seconds** of inactivity in a timed menu (Main, Settings, Brightness, Speed
or Info) returns the interface to the default blue Status mode, resetting the
main mode and cursor. The Inverter portal is **not** a timed menu: it does not
time out, so an armed inverter keeps running. A tap leaves the portal (and
disarms); the timed menus still return to Status on their own.

### No Very-Long-Hold

There is no very-long-hold gesture in V1.9. The V1.8 two-gesture model has only
tap and hold; one press cannot produce two events. To stop the inverter, hold
in the portal (it toggles arm/disarm), or tap out of the portal (which disarms).
To blank the unit, use **Settings → Shutdown**.

### Shutdown Mode

Software sleep: LEDs cleared, brightness zero, wait for button release, then wake on
a **500 ms hold**, restoring brightness and Status mode. The bridge is disarmed on
entry. The button service is re-armed during the wake press so the same press
cannot also open the menu or fire a hold. The loop is not throttled while asleep, so
the input sensors keep sweeping and a battery arriving during sleep is noticed;
the power mode changes, but only the 500 ms hold wakes the board.

### USB BOOTSEL Mode

Clears the LEDs, waits 40 ms, disables the hardware watchdog (otherwise it
would reset the chip out of BOOTSEL ~500 ms later), and calls
`reset_usb_boot(0, 0)`. The bridge is disarmed first.

### Startup Sequence

1. `powerBegin()` parks all four gate-driver inputs low (SIO outputs, LOW) before
   anything else; the watchdog is enabled (500 ms) inside it, and setup feeds it
   immediately after `powerBegin()` returns.
2. FastLED is initialised for the five WS2812B LEDs; dither disabled; brightness
   applied; LEDs cleared.
3. The entropy and button services are initialised (entropy feeds the 5V toy modes only),
   and the watchdog is fed again before the sweep.
4. A short startup sweep across all five LEDs (HSV hues, 18 ms per LED), feeding
   the watchdog after each step, then a 70 ms delay with a final watchdog feed.
5. The interface enters the default Status mode.

The ADS7128 is probed at 400 kHz first. Every probe also forces a known state:
stop the sequencer (`SEQUENCE_CFG = 0`), manual conversion mode
(`OPMODE_CFG = 0`), no averaging (`OSR_CFG = 0`), all channels analog
(`PIN_CFG = 0`) and no appended status (`DATA_CFG = 0`), then enables the
statistics module (`STATS_EN`) and reads it back. The reset values are the same,
but the probe is also the recovery path after a bus glitch, so the state is
written rather than assumed. A chip that answers only at 100 kHz is detected and
reported (`WARN: ADS7128 only at 100 kHz; arming disabled`), but the bridge
cannot be armed on that bus; the 400 kHz probe is retried every 500 ms while the
bridge is disarmed. The I²C timeout is capped at 2 ms so a stuck bus cannot
block the loop. A missing chip is reported on Serial and disables arming but
does not latch a fault.

### Main Program Loop

On every iteration:

1. `powerService(now)` — watchdog feed, ADS probe retry and sampling, temperature
   reads, RMS update, 100 Hz control loop, state machine, serial reporting. The PWM
   compares are not written here: the 20 kHz carrier-wrap ISR advances the sine
   and writes all four compares once per carrier, while the control tick only sets
   the amplitude.
2. If in sleep mode, run the shutdown update and return.
3. Update the entropy service — only in 5V mode; it is skipped in inverter mode.
4. Check the timeout for the timed menus (Main, Settings, Brightness, Speed, Info).
   The Inverter portal is not timed.
5. Poll the button (tap/hold) and dispatch gestures.
6. Render the current UI state and call `FastLED.show()` at the 16 ms frame interval.

### Power Stage

#### Topology

Battery 11–14 V → `Rsense1` → LM5122 boost → **21.75 V bus** → UCC27735 gate
drivers → Q3/Q4/Q5/Q6 H-bridge → 12 V winding of a Triad **VPT24-6670** → 115 V
winding → **120.0 V RMS regulated outlet**. The LM5122 runs in hardware; the MCU
only generates PWM. The U5/U6 VDD rails and the bootstrap diodes run from CSP
(the 11–14 V battery rail), not the 21.75 V bus.

The bus is set by the LM5122's own 1.2 V feedback reference:
`1.2 × (1 + 64.9/3.79) = 21.749 V`, with `Rfbt1` = 64.9 kΩ and `Rfbb1` =
3.79 kΩ. With 1 % resistors and a 1.188/1.2/1.212 V reference the tolerance
band is 21.13 V to 22.39 V.

#### How the outlet is regulated

**The board has no isolated output sense**, so the firmware regulates an
*estimate* of the outlet rather than a measurement of it. It:

1. measures the **drive winding** (12 V) RMS from the bridge midpoint
   differential (`AIN2 − AIN3`);
2. estimates the output power from the battery-side power (`AIN0` × `AIN4`),
   less the auxiliary load, times an efficiency constant;
3. estimates the outlet from the drive and the load with the transformer's
   series impedance (droop compensation):

   ```
   V_out_est = A_DROOP × V_drive_rms − B_DROOP × I_sec_est
   ```

   solved in closed form (see `outletEstimate()`);
4. closes the loop on `V_out_est`.

`A_DROOP` is the transformer's **no-load** ratio and `B_DROOP` its series
impedance referred to the 115 V secondary. The nameplate 12.0 V is a
**full-load** rating, so the open-circuit secondary is 12.0 × 1.08 = 12.96 V and

```
A_DROOP = 115 / 12.96 = 8.8735
B_DROOP = (12.96 − 12.0)/13.34 × A_DROOP² = 5.666 Ω
```

`115/12 = 9.583` is the *full-load* ratio and is wrong here: it overstates the
outlet by 8 %, so the firmware would believe the outlet was at 120 V when it
was really at about 111.5 V.

**Both constants are the transformer's catalogue values, used as they come.**
Nobody fits them to their own unit and nobody has to calibrate anything.

How far off can that be? The one thing the model does not know is the unit's own
regulation *r*: the catalogue says 8 % TYP with no published maximum. For a
transformer regulating *r*, the no-load secondary is `12.0 × (1 + r)` V, the
no-load ratio is `k = 115 / (12.0 × (1 + r))` and the series impedance referred to
the 115 V winding is `Z = (12.0 × r / 13.34) × k²`. The firmware asks for the
drive that satisfies the model at 120.0 V, and the real outlet is then
`k × V_drive − Z × I_sec`:

| regulation *r* | *k* | *Z* (Ω) | 0 W | 25 W | 50 W | 75 W | 100 W |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 % | 9.0409 | 4.412 | 122.26 | 122.55 | 122.83 | 123.11 | 123.40 |
| 7 % | 8.9564 | 5.051 | 121.12 | 121.26 | 121.40 | 121.54 | 121.68 |
| 8 % | 8.8735 | 5.666 | 120.00 | 120.00 | 120.00 | 120.00 | 120.00 |
| 9 % | 8.7920 | 6.258 | 118.90 | 118.76 | 118.63 | 118.50 | 118.36 |
| 10 % | 8.7121 | 6.828 | 117.82 | 117.55 | 117.29 | 117.03 | 116.76 |
| 11 % | 8.6336 | 7.376 | 116.76 | 116.37 | 115.98 | 115.59 | 115.20 |

So the catalogue constants hold the outlet **within 3 % of 120.0 V RMS** across
the whole load range for any transformer regulating between **6 % and 10 %**,
which brackets the 8 % TYP value and covers the spread between units out of the
same box. At 11 % the error reaches −4 %.

That is the **droop-model term only**, and it assumes the drive RMS is measured
accurately. It is not the as-built accuracy: the ADS7128 sweep adds a few
percent (see Measurements), the 3.3 V rail is ±1–2 %, and the dividers are 1 %,
so the total without a per-unit calibration is about **±8 %**, not ±3 %. A
meter on the outlet is the only way to know the real voltage, and a per-unit
calibration is the only way to tighten it.

The estimate of the output *power* is about 12 % high (`ETA_BUCK_HBRIDGE`
assumes 0.92 for the whole chain where the transformer alone is 0.89); that
error is proportional to the load, so it lands in the same place as the droop
error and needs no separate correction.

The droop model is the largest single term, but the measurement chain is not
calibrated. Until a unit is checked against a meter, treat the outlet as
accurate to about **±8 %**, not ±3 %. If it reads outside that, check the
transformer wiring and the boost bus before blaming the constants.

> [!CAUTION]
> **Nothing on this board senses the 120 V RMS side.** There is no voltage and
> no current measurement after the transformer, so nothing in the firmware can
> see what the 115 V winding is doing. The outlet voltage is an estimate, and
> the only way to know the real outlet voltage is to measure it with a meter.
> Treat the output as live mains and do not expect the firmware to notice a
> fault on the 115 V side.

A direct isolated output sense (an AMC1311B) comes with a later Lamoka1 model.
Until it does, the 125 V receptacle ceiling is enforced on the estimate.

#### PWM dead-time scheme

The H-bridge has no hardware dead-time generator; the UCC27735 has interlock but no
built-in dead time (datasheet §6.3.1), so dead time is entirely firmware's job.
The scheme is checked against the RP2350 PWM’s documented behaviour (the SDK’s
`hardware/pwm.h` states that a counter-compare write while running is
double-buffered and takes effect at that slice’s next wrap) and a tick-level
model of the three phase-offset slices, including sine and random duty steps
and ISR delays from 0 to 1000 ticks:

| GPIO | Leg / side | PWM slice / channel | Polarity | Compare (CC) |
| --- | --- | --- | --- | --- |
| 1 | A high | slice 0, channel B | non-inverted | `dA·T` |
| 2 | A low  | slice 1, channel A | inverted    | `dA·T + 2·dt` |
| 3 | B high | slice 1, channel B | non-inverted | `dB·T` |
| 4 | B low  | slice 2, channel A | inverted    | `dB·T + 2·dt` |

All three slices share `TOP = 7499` (T = 7500 ticks), divider = 1 (150 MHz PWM
clock), up-counting mode. Before enabling, the counters are phased:

* slice 0 CTR = 0
* slice 1 CTR = +dt (75 ticks)
* slice 2 CTR = +2·dt (150 ticks)

with `dt = 75` ticks = 500 ns. The inverted-channel compares are delayed by
`2·dt` and rounded to whole ticks (truncation would shave up to a tick off the
programmed gap). Combined with the phase offsets this gives each leg a **500 ns
gap on both edges** for any duty in the allowed band, which is why `|m|` is clamped to
`PWM_M_MAX ≈ 0.9597`. The tick model shows zero overlap and a minimum 75-tick
gap on all four edges of both legs across the full modulation range, including
the extremes and the dynamic case where the sine is rewritten every carrier and
the three slices latch at different instants.

Note: GPIO 2 and GPIO 3 share slice 1 and therefore share one counter/phase. This
is not a defect — the scheme does not require a per-channel phase inside a slice;
the second edge's delay comes from the per-channel compare offset (`+2·dt`), which
is independent per channel even on a shared slice.

#### What the transformer winding actually sees

This is the one part of the modulation that is easy to misread, so it is worth
stating plainly: **the drive is a 20 kHz unipolar PWM with the 60 Hz
fundamental riding on it — not a 60 Hz sine, and not a bipolar 20 kHz square
wave.**

The two legs are nearly in phase, not 180° apart: slice 1 carries leg A's low
side *and* leg B's high side, and the three counters are only `dt` and `2·dt`
apart. The differential across the primary is therefore a one-sided pulse train
whose per-carrier average is `m · Vbus`.

Two consequences, and they pull in opposite directions:

* **The regulation model is correct.** The 339 Hz filter on each midpoint
  (C29/C30 across the 10 kΩ bottom resistor) turns the switching node into its
  average, so what the ADS7128 measures is the 60 Hz fundamental. Its RMS is
  `m · Vbus / √2` — exactly what the droop estimator assumes. A tick-level
  model of the PWM peripheral confirms this: the carrier-average differential
  is exactly `m · Vbus`, and the 60 Hz fundamental of the drive is `M · Vbus`.
* **The transformer and the outlet see the whole waveform.** Over a mains
  cycle the modulation is a sine, so the cycle mean square is
  `Vbus² · mean|m| = Vbus² · 2A/π` and the total RMS of the differential is
  about **1.16× its 60 Hz fundamental** at the design point — 16.8 V against
  14.5 V at m = 0.941. (A constant-m carrier gives a larger ratio, √(2/m),
  which is not the operating case.) The winding currents are unaffected
  (they are set by the load and stay sinusoidal: 6.9 A of 13.34 A on the 12 V
  side at 100 W), and the carrier's volt-seconds balance over every carrier
  period, so the core does not walk up — but there is 20 kHz core loss and the
  outlet carries the carrier. A later board that puts each leg on its own
  slice (leg A on slice 1 = GPIO2/GPIO3, leg B on slice 2 = GPIO4/GPIO5, the
  two slices 180° apart) would give a true bipolar drive; that is a
  pin-assignment change, not a firmware change.

#### Carrier-synchronous sine generation

The modulation is not computed in the main loop. A 60 Hz phase advances in the
**20 kHz carrier-wrap ISR on slice 0** (`onPwmWrap`, the exclusive `PWM_IRQ_WRAP`
handler), which reads a 64-point sine table with linear interpolation and writes
all four compare registers once per carrier period. The main loop's 100 Hz
control tick only updates the amplitude (`modAmp`). Slice 0 wraps last in the
three-slice sequence, so the ISR runs after all three have wrapped and leaves
nearly a full carrier before the next slice latches; all three then latch the
same value at their next wraps. Main-loop jitter therefore cannot make the
phase-offset slices latch different duty values, and the 500 ns gap holds even
when the loop is busy. Interpolation keeps the per-carrier amplitude step close
to the 60 Hz derivative (~0.019 at m = 1) rather than the coarser raw table
step, keeping the duty inside the dead-time band.

#### Arming and state machine

The bridge is disarmed at boot and can only be armed from the Inverter portal.
An arm request is accepted only when **all** of the following are true:

* no fault is latched;
* the input rail reads inside 11–14 V (otherwise the arm is refused);
* the ADS7128 answered a probe made at **400 kHz**;
* a full weighted sweep of all five ADS7128 channels has completed, and every
  channel is fresh (less than 50 ms old);
* both TMP235 readings are inside their −40…150 °C specified range.

Otherwise the request is refused with `ARM refused: fault latched`,
`ARM refused: no sensors`, `ARM refused: I2C not at 400 kHz` or
`ARM refused: sensors not ready` or `ARM refused: input rail out of 11-14 V`.
Arming is **idempotent**: a second arm request
does not reset the state machine, so it cannot stop a running bridge.

Once armed it sequences automatically:

`POWER_IDLE` → (sensors valid and input rail in range) → `POWER_WAIT_BUS`
→ (21.75 V bus within ±0.90 V of 21.75 V) → `POWER_STARTING` (soft-start ramp
over 1.5 s, raising m from 0 to 0.30) → `POWER_RUNNING` (closed-loop regulation
toward 120.0 V RMS at the outlet).

While running, the bus must stay within 21.75 ± 1.5 V; up to three consecutive
out-of-range control ticks (30 ms) are tolerated before the fault latches, so a
single load-dump excursion does not stop the inverter. The grace counter and the
debounce counters are file-scope state cleared by `startBridge()` and
`stopBridge()`; a new run never inherits them from the previous one. The
input-rail hysteresis is reset by `stopBridge()`, but deliberately retained
across `startBridge()`: the `WAIT_BUS` gate proves the rail live on the same
tick, and clearing the hysteresis there would coin-flip a battery sitting
exactly on the 11 V edge.

While disarmed and not faulted, the ADS7128 probe is retried every 500 ms — the
400 kHz probe first, every time — so a recovered chip is picked up without a
reset. Clearing a fault forces a fresh 400 kHz probe and a full five-channel
sweep, and clears the clock flag so the high-speed bus has to be proved again
before the next arm. A probe or fault clear deliberately does **not** zero the
AIN0 timestamp: the power-mode detector must not read “we just re-probed the
ADC” as “the battery was removed”. Only a genuinely stale rail reading (0.5 s
without a sample) leaves inverter mode.

Disarming at any time parks the gates low and returns to `POWER_IDLE`. Disarm is
idempotent too. A fault always clears the armed flag before it parks, so `FAULT`
and `ARMED=Y` can never both be true. Sleep mode, BOOTSEL entry and leaving the
Inverter portal all disarm first. The 16 s timeout applies only to the timed
menus, which are entered with the bridge already disarmed; the portal itself is
not timed and keeps an armed inverter running.

#### Protections

Evaluated only while armed. Arming is inhibited (not faulted) when sensors are
absent at the arm attempt; a sensor that fails while the bridge is armed faults
the bridge instead.

* Over-current: input current ≥ 26 A for 2 consecutive control ticks (20 ms),
  so a single noisy INA240 sample cannot stop the inverter (warning at 22 A).
  The battery current crests near 20.4 A at 100 W on an 11 V battery, so both
  thresholds sit above the rated-load crest and below the boost's 37.5 A peak
  current limit.
* Over-temperature: either TMP235 ≥ 85 °C (warning at 60 °C).
* Input rail out of 11–14 V (±0.2 V hysteresis, debounced 30 ms like the
  other trips). The hysteresis memory starts in the wide window: a strict
  first sample at exactly 11.0 V plus a millivolt of noise would coin-flip an
  instant fault on a good battery, while a truly bad rail fails even the wide
  window — so the wide start loses nothing.
* Bus voltage out of 21.75 ± 1.5 V while running (the start window is ±0.90 V).
* Output over-voltage: estimated outlet > 126.0 V RMS (120.0 V × 1.05), debounced
  over 2 consecutive control ticks (20 ms) — one tick rejects a single fit
  outlier, twenty milliseconds still keeps the drive inside the receptacle
  rating. The hard ceiling is `OUTLET_V_MAX` = 125 V, the NEMA 5-15R
  receptacle rating; this trip is the backstop above it.
* Output out of reach: the regulator is pinned at the PWM clamp
  (`PWM_M_MAX` = 0.959733) and the estimated outlet is still more than 0.5 V
  below the target, for 20 consecutive control ticks (200 ms). It is
  evaluated before the load limit below, and neither the overvoltage check
  (which needs the estimate above 126 V, the opposite of below-target) nor
  the bridge-missing check (which needs the measured drive far below the
  commanded drive, where this needs it tracking the clamp) can mask it; it
  is debounced because the integrator needs about 100 ms to walk into the
  clamp after a load step. Only
  the PWM clamp counts: the drive ceiling also carries the `OUTLET_V_MAX`
  receptacle limit, which binds at low load, and sitting at that ceiling is
  correct behaviour rather than a failure.
* Load too heavy: estimated output power > 150 W for 50 consecutive control
  ticks (500 ms). The VPT24-6670 is 160 VA, and above that limit the outlet is
  asking for more than the winding can pass continuously. The estimate runs
  about 12 % high, so this is roughly 135 W at the outlet — 85 % of the 115 V
  winding's current rating and 70 % of the 12 V winding's. It is only
  evaluated while the bridge is running, never during the soft-start ramp.
* Output missing: a proportional plausibility check — expected output =
  m·vBus·`A_DROOP`/√2; if the expected value exceeds 15 V and the measured
  output stays below 60 % of it for 5 consecutive 100 Hz ticks, the fault
  `bridge output missing` latches. This monitors the bridge midpoints, not the
  outlet: an open transformer secondary is invisible to these dividers.
* DC offset on the primary > 0.5 V for 2 consecutive least-squares estimates (a new estimate about every millisecond; see Measurements). The trip is evaluated on **every** new fit in `updateRmsAndDc()`, not on the 100 Hz control tick, because it has to react inside the saturation window. The transformer's flux budget puts it at its saturation knee
  11–13 ms after a 1 V offset appears — a flux budget of about 0.011 V·s, so
  the knee for an offset X is 11/X ms. The DC estimate is the mean of a
  one-mains-cycle window **measured in time** (16.667 ms; that window is what
  rejects the 60 Hz fundamental), and after a step of X it only reaches the
  0.5 V threshold once a fraction 0.5/X of the window has been filled with the
  offset, so the detection takes roughly 16.667·(0.5/X) ms plus a few estimate intervals.
The table gives the measured figures; the simple formula is only an
approximation, because the fit weights the samples:

  | offset | detection | saturation |
  | --- | --- | --- |
  | 0.5 V | 15.7 ms | 22.0 ms |
  | 1.0 V | 9.0 ms | 11.0 ms |
  | 2.0 V | 3.2 ms | 5.5 ms |

  These are host-model figures from the simulator, which runs the firmware's own
  sweep with an I2C timing model. The bench must confirm the real figures.

  A 1 V step at full modulation therefore trips at about 9.0 ms against an
  11 ms knee -- roughly 2 ms of margin in the host model; the bench must
  confirm it. A 5 V or 10 V step saturates in 2.2 ms or 1.1 ms, faster than any
  windowed 60 Hz estimate can resolve; those are supervisory-only, and the
  hardware has to survive them. The same applies to an offset already
  present at start-up: it is caught during the soft start, where the
  modulation (and the AC flux) is still low and the offset has more flux
  margin -- not at full modulation.

  The fit's DC noise is about 0.1 V at full modulation (the 20 kHz carrier
  aliases into the 339 Hz midpoint filters), so the 0.5 V threshold sits
  about 5x above the noise, and two consecutive estimates make a false trip
  unlikely without slowing the resolvable cases.

  The window is inherently least-squares, not a mean: AIN2 and AIN3 are
  sampled at different instants and held until the next sweep, so differencing
  the held values gives a staircase whose 60 Hz content aliases against the
  sweep. The old count-based window made this concrete: counting 128 samples
  ran 21-26 ms, not one mains period, and the uncancelled fundamental put up
  to 4 V of false DC into the estimate and stopped the inverter at m ~ 0.11
  during soft start. A plain mean over the same samples cannot be fixed by
  counting in time instead -- it still sees the staircase. The per-channel fit
  removes the fundamental exactly, on any span of 12.5 ms or more, because
  each sample carries the carrier phase its conversion started at.
* Sensor stale: checked before the rail/bus comparisons so a dead bus is attributed to the sensor; while driving, any ADS7128 channel older than 50 ms faults the bridge. A chip whose ADC has stopped but whose I2C still answers is caught a second way: while `POWER_RUNNING` and the modulation is above 0.10, three identical 12-bit codes in a row on either midpoint mean the data is dead. The detector is deliberately **not** armed during soft start: at m = 0 both midpoints sit at Vbus/2 and a healthy 12-bit channel can easily return the same code three times, which would abort every start. A dead ADC during soft start is still caught by
`bridge output missing` once the commanded drive exceeds 15 V (five 100 Hz
ticks, 50 ms). The DC-offset trip stands down while a repeat is pending, so the
stale samples cannot misname the fault as a DC offset first. A chip that stops
converting without NACKing would otherwise leave the protections comparing
frozen data.
* No drive measurement: the fit is allowed to be invalid for the milliseconds it takes to fill at the start of a run, but a run that never regains one faults after 500 ms -- without it the DC, over-voltage and bridge-plausibility checks are all blind at once.
* Temperature sensor invalid: either TMP235 outside its -40...150 C specified range (an open or shorted sensor, not a temperature), debounced 30 ms. Over-temperature itself (>= 85 C on either sensor) is debounced 30 ms too; a converter glitch is shorter than that, a real thermal event is far longer.
* ADS7128 communication failure while armed (NACK or read error; every failure path goes through one `adsFail()` so the presence flag, the 400 kHz flag and the sweep state can never drift apart).

Over-current and over-temperature faults are latched and require an MCU reset.
Any other fault can be cleared from the Inverter portal by **holding** the button
(hold once to clear; hold again to arm), which disarms the bridge and forces a
fresh ADS7128 probe plus a full sweep — recovery does not need an MCU reset.

#### Measurements

The ADS7128 (7-bit address `0x10`, ADDR open) is scanned on a 15-step weighted
schedule: 12 of the 15 conversions are the two bridge midpoints (AIN2/AIN3),
and the slow channels (AIN0 input rail, AIN1 21.75 V bus, AIN4 INA240) are
each read once per sequence. The fitted part is the INA240A2DR (50 V/V gain)
across the 2 mΩ RCS1 shunt, giving `INA240_V_PER_A` = 0.100 V/A. The 3.3 V
ADC rail therefore spans 33 A full scale, which is above the 26 A software
trip and the ~20.4 A crest expected at 100 W on an 11 V battery. (Earlier
V1.9 drafts assumed the A1 20 V/V / 0.04 V/A grade; that scaling is incorrect
for the October 29 2026 turnkey BOM and would have reported 2.5× the true
current.) REF1/REF2 are grounded, so reverse current reads as 0 A. In the host
I2C model (400 kHz, the firmware's own transaction sequence) a conversion
costs about 0.84 ms, so a sequence takes about 12.6 ms, each slow channel is
sampled about every 12.6 ms, and each midpoint about every 2.1 ms (about every
millisecond combined, since the two midpoints alternate). These are model
numbers, not silicon measurements; the bench must measure them. A plain
five-channel round-robin gave the midpoints only 270 Hz and made the DC
estimate need a full cycle of held values; the weighted sweep gives each
midpoint a fresh sample every ~2 ms. The I2C timeout is capped at 2 ms so a
stuck bus cannot block the loop for the default 1000 ms.

Every probe writes `SEQUENCE_CFG = 0` (stop, manual sequence), `OPMODE_CFG = 0`
(manual conversion), `OSR_CFG = 0` (no averaging), `PIN_CFG = 0` (all channels
analog) and `DATA_CFG = 0` (no appended status), then enables `STATS_EN` and
reads it back. A conversion is then: write the channel number to
`CHANNEL_SEL` (its low nibble is `MANUAL_CHID`), set `CNVST`, poll `OSR_DONE`
(briefly), and read the two `RECENT_CHx` bytes as a continuous block. The
12-bit result is **left-aligned** in those two bytes (`(MSB << 8 | LSB) >> 4`),
which is what `adsCodeToVolts()` assumes. The probe writes the mode registers
explicitly because it is also the recovery path after a bus glitch; a device
left in auto-sequence or autonomous mode would not honour the manual
`CHANNEL_SEL` + `CNVST` path.

Each midpoint channel keeps its own 32-entry ring of `(time, volts, sin, cos)`
samples, with the 60 Hz carrier phase captured when the conversion *started*
(the conversion is ~2 us but the I2C frame around it is hundreds of
microseconds). `updateRmsAndDc()` fits each ring separately to
`v = DC + a*sin + b*cos` over the last 16.667 ms and differences the two DC
intercepts (the DC estimate) and the two fundamentals (the drive RMS). The fit
needs at least 4 samples spanning at least 12.5 ms of phase, and its normal
matrix must be well conditioned; otherwise it reports invalid and the run
counts toward the 500 ms "no drive measurement" fault. A fit older than 5 ms
with no new sample is dropped rather than trusted. Both rings are cleared when
the bridge starts and when it stops, so a run never inherits the tail of the
previous one.

The same 16.667 ms window is what rejects the 60 Hz fundamental from the DC
estimate -- but by least squares, not by averaging: a one-cycle mean only
cancels a sinusoid sampled uniformly, while the held midpoint staircase
aliases against the sweep and can leave volts of false DC in the mean. The fit
removes the fundamental exactly on any span of 12.5 ms or more, which is why
the window cannot simply be shortened to make the DC trip faster.

A full weighted sweep completes only when every channel has been seen at least
once (`adsSeenMask`); `sensorsOk` additionally requires the 400 kHz bus, every
channel fresh within 50 ms, and both temperatures plausible. While driving, the
same freshness is re-checked every control tick and a stale channel faults.

The driver clears `OSR_DONE` with a **plain register write**, not with the
"set bit" opcode: `OSR_DONE` is a write-1-to-clear bit (datasheet Table 12),
and the set-bit opcode is documented to *set* bits (datasheet §8.5.2.2). If
`OSR_DONE` does not assert within 200 µs -- which is a hundred times the
conversion time -- the driver does not fault: it reads the result, which is
long since ready, and prints `WARN: ADS7128 OSR_DONE did not assert` once.
This matters because with the averaging filter disabled (`OSR_CFG` = 0, which
the probe writes explicitly and the datasheet defines as "No averaging") the bit is
documented as the *averaging* status and may never assert at all. A genuinely
dead chip is still caught: the result read fails and raises `ADS7128 read`.

Dividers: AIN0 x0.2151, AIN1 x0.1282, AIN2/3 x0.1282. `R27`, `R29` and `R31`
are all 68 kΩ against 10 kΩ bottoms, so every one of them has a 25.74 V full
scale; the bus sits at 2.79 V, well below the 3.3 V clip.

The drive RMS is measured from the bridge midpoint differential and the outlet
is **estimated**, not measured: `V_out_est = A_DROOP x V_drive_rms -
B_DROOP x I_sec_est` with `A_DROOP` = 8.8735 and `B_DROOP` = 5.666 ohm -- the
transformer's catalogue values, used as they come, with no per-unit fitting.
See "How the outlet is regulated" above for the ±3 % bound. Regulation gain:
0.0003 per 10 ms tick per volt of error, with the amplitude step slew-limited
to 0.010 per tick. The drive the target needs at a given load is
`m = (V_target + B_DROOP x I_sec) x sqrt(2) / (A_DROOP x V_bus)`: 120 V needs
m = 0.879 at no load, 0.897 at 50 W and 0.914 at 100 W on a nominal 21.75 V
bus, and 0.941 at 100 W at the bottom of the bus band -- about 2 % of headroom
against the 0.959733 clamp, and only for a transformer that regulates 8 %.

> [!WARNING]
> The output-voltage, output-missing and DC-offset checks are **supervisory**, not
> fast protection: the ADS7128 sweep is millisecond-scale and the control loop runs at
> 100 Hz. Final protection against fast faults is the LM5122's hardware current
> limit. Do not rely on this firmware as the sole protection.

#### Watchdog

A hardware watchdog of 500 ms is enabled in `powerBegin()` and fed from
`powerService()` every loop, as well as during the boot LED sweep (after each
18 ms step and after the 70 ms closing delay). On reset the UCC27735's input
pull-downs bring the gates low.

#### Serial protocol

`Serial` at 115200 baud. State changes are printed as `STATE: <name>`; a
one-second report prints

```
<STATE> ARMED=<Y/N> SENS=<Y/N> MODE=.. I2C=.. VIN=.. VBUS=.. VOUT=.. VPRI=.. VDC=.. RMSV=.. POUT=.. ISEC=.. UNSUP=.. IIN=.. Tctrl=.. Tinv=.. m=.. MMAX=.. MREQ=.. DLIM=.. SAT=.. CLAMP=..
```

with the modulation index at three decimals. The wire tokens are `I2C=` (the bus the ADS7128 answered on: 400, 100, or 0), `VDC=` (the differential DC intercept in volts), `RMSV=` (1 while the fit is valid, 0 otherwise); `VOUT` is the droop-compensated
**estimate** of the outlet, `VPRI` the measured 12 V drive winding RMS, `POUT`
the estimated output power, `ISEC` the estimated 115 V winding current,
`UNSUP` the "drive cannot support the load" flag, `MMAX` the PWM clamp,
`MREQ` the modulation the target needs at the present load and bus, `DLIM`
the ceiling the regulator is held to, `SAT` the "regulator pinned at that
ceiling" flag and `CLAMP` the "that ceiling is the PWM clamp" flag. The last
six are what the bring-up procedure reads to see how much modulation margin is
left. Faults print `FAULT: <reason>`, warnings `WARN: input current` /
`WARN: temperature` / `WARN: ADS7128 OSR_DONE did not assert` / `WARN: ADS7128 only at 100 kHz; arming disabled` / `WARN: ADS7128 not found at boot` (current and temperature warnings re-print after a stop or fault clear while the condition persists; the not-found warning prints once at boot when the chip answers on neither speed), and arming prints
`ARMED` / `DISARMED` (or `ARM refused: fault latched` / `ARM refused: no
sensors` / `ARM refused: I2C not at 400 kHz` / `ARM refused: sensors not ready` / `ARM refused: no battery (5V mode)` / `ARM refused: input rail out of 11-14 V`).
A cleared fault prints `Fault cleared (disarmed)`; clearing an
over-fault is refused with `CLEAR ignored: over-fault latched`.

### V1.9 Overall

V1.9 combines the complete five-LED Portal Interface Engine with the Lamoka1/2
power stage:

* Five individually controlled WS2812B RGB LEDs
* Single two-gesture button interface (tap/hold, V1.8 debounce and timing);
  one physical press cannot produce two events
* Persistent menu cursors and a mode-dependent home menu (three items in
  inverter mode, five in 5V mode)
* Status display plus the V1.8 toy modes in 5V mode; Inverter portal instead
  in inverter mode; no games anywhere
* Adjustable brightness and animation speed, an information interface
* Automatic timeout for the timed menus; software shutdown and wake-up;
  USB BOOTSEL entry
* An Inverter portal for arming, status display and fault clearing — tap exits
  (and disarms), hold clears/arms; the portal itself never times out, so an
  armed inverter keeps running
* A firmware-generated H-bridge PWM with 500 ns dead time on both edges, the sine
  advanced by a 20 kHz carrier-wrap ISR on slice 0 with a 64-point interpolated
  table
* Autonomous boost start-up sequencing, closed-loop regulation toward a
  120.0 V RMS target at the outlet, from a droop-compensated estimate of the
  outlet rather than a direct measurement
* Over-current, input-rail, bus-voltage, over-temperature and temperature-sensor, output over-voltage /
  output-missing, output-out-of-reach, load-too-heavy, DC-offset, sensor-stale and
  no-drive-measurement, and ADS7128 communication protection; non-over faults clear from the portal with an
  automatic ADS re-probe and full sweep
* A 500 ms hardware watchdog

The power stage has still never been energised. The 120 V RMS target is
regulated from an **estimate** of the outlet: the board has no isolated output
sense, so nothing in the firmware can see what the 115 V winding is doing. The
transformer model alone holds the outlet within about 3 % of 120.0 V RMS
without per-unit calibration, but the measurement chain adds a few percent, so
treat the as-built unit as about ±8 % until it is calibrated against a meter. A
meter is the only way to know the real outlet voltage.

What this prototype does not have: no reverse-polarity protection, the
board's logic ground is not protective earth
— `J5` pins 3/4 are on their own `/PE` net and the harness has to bond that
to a chassis PE stud (Class I) or the unit has to be marked double-insulated
(Class II) — the TMP235s sense board temperature rather than
FET junction temperature, and there are no gate-source bleed resistors. A
direct isolated output sense (AMC1311B) comes with a later Lamoka1 model.
Treat every claim in this document, including the dead-time and protection logic
above, as something to re-derive from the KiCad source and verify on a scope
before the board is powered. See `AGENTS.md` ("The power stage") for the open
findings and bench requirements.