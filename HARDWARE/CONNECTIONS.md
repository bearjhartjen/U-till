# U-till — CONNECTIONS

How every part in `u-till.kicad_sch` connects to every other part: the three hierarchical
sheets (Power / Control / Matrix), the nets that cross between them, the power budget that
makes the connections legal, and the firmware contract that the hardware assumes.

Generated and cross-checked against the assembled project netlist on 2026-12-05;
flash section corrected 2026-12-07 (U9 removed); microSD subsystem added 2026-12-07;
§3/§4 pin tables and the counts below regenerated from the netlist on 2026-12-07.
**Project ERC: 0 violations (0 errors, 0 warnings, `--severity-all`). 758 components,
421 nets, 41 explicitly-no-connected pins, 0 floating pins.**
Every table below is machine-generated from the netlist, not hand-typed.

> **Board state:** the F8 import is **done** — all 15 SD references (`J4`, `U16`, `D5`,
> `C70`–`C73`, `R47`–`R54`) are on the board with correct net assignments, the seven `U1` pad
> no-connects became real nets, and every schematic-connected pad is netted on the board
> (checked pad-by-pad against the netlist; `ANT1` is the one component with no footprint).
> Design gate **PASSES**: ERC 0 violations, DRC 0 violations,
> 757 footprints. What remains is physical, not logical: place the SD island at the board edge,
> route, re-render (§12b steps 3–5). Routing waits on the microSD entry in `DESIGN_NOTES.md` —
> Bear defines the component there first; that gate is his.

---

## 0. How to read this file

* Net names in **backticks** are the names used in the schematic. Labels (`SDA`, `RESET`,
  `+3V3`, `MATRIX_DIN1` …) join sheets automatically; a net prefixed with a sheet name
  (`Power/SYS`, `Control/DVDD`) is local to that sheet.
* `*(unconnected)*` means a deliberate no-connect flag, listed in §9 with the reason.
* §1 is the block diagram, §2 the power tree and budget (§2b is the microSD share), §3–5 the
  per-sheet pin tables, §4b the microSD subsystem in full, §6 the sheet-to-sheet hookups,
  §7 the layout rules that make these connections work, §8 the firmware contract, §9 spares/opens,
  §10 verification, §11 known risks, §12 bring-up.

---

## 1. Block diagram

```
  USB-C 5 V                                  1S 2 Ah LiPo pack (Mikroe MIKROE-1120)
  J1 (14P, CC Rd 5.1k, ESD D3)                        J2 (JST-XH)
        │ VBUS                                                │ BAT_RAW (unprotected)
       F1 3 A fuse + D2 SMAJ5.0A                               │ Q1 AO3401A reverse-polarity
        │ VBUS_F                                               ▼ BAT_P (protected: every IC pin
        │                                                      │        that touches the cell)
        ├────────────► U10 BQ25619 charger ──── BAT_P ◄────────┤
        │                    │ PMID (unused boost)            │ 10 Ω + 100 n ──► U14 MAX17048
        │                    │ SW ── L2 1 µH ──► SYS          │ (gauge CELL + VDD also on BAT_P)
        │                    │ SYS ──► REGN/BTST/TS/…         │
        │                    ▼                               ▼
        │                  R36 10 mΩ system shunt ──► U15 INA226 (IN+/IN−, VBUS=VSYS)
        │                    │
        │                    ▼ VSYS  (system rail, load side of the shunt)
        │            ┌───────┴────────┐
        │            ▼                ▼
        │      U11 TLV61070A     U12 TPS63802        EN of U11 = BOOST_EN (MCU kills the matrix)
        │      5 V boost         3.3 V buck-boost     EN of U12 = hard-wired to VSYS
        │      L3 2.2 µH         L4 0.47 µH
        │      FB 816k/90.9k     FB 511k/91k  → 4.99 V / 3.30 V
        │            │                │
        ▼            ▼                ▼
  USB_DP/DM     +5V (617 pins)     +3V3 (53 pins)  ──► U13 TPS3838K33 supervisor ──► RESET
            │     │                   │                (2.93 V threshold, 10 ms)      │
            │     ▼                   ▼                                              │
            │  4× 74AHCT1G125 ──► 330 Ω ──► MATRIX_DIN1..4 ──► 300 × XL-1010RGBC     │
            │      (level shift 3.3 V → 5 V, one 100 nF per LED)                     │
            ▼                                                                         ▼
        U1 RP2354A  ◄─── UART1 (GPIO4/5) ──► U2 ESP3-C6FH4 ──► CLCCL ──► PCB antenna
            │ QSPI internal ──► 2 MiB W25Q16JVWI (stacked in U1)  ▲ BOOST_EN, ESP_EN, ESP_BOOT, CHG_INT,
            │ SPI0 GPIO22/23/20 ──► J4 microSD, 1-bit SPI mode    │  BAT_ALRT, PWR_GOOD, SDA, SCL
            │  CS = GPIO21 (SIO), CD = GPIO26, PWR = GPIO27       │
            │ ADC3 ◄── U8 TMP235A2 (1 k + 680 p)                 │
            └ SWCLK/SWDIO ──► J3 debug header

   +3V3 ──► U16 TPS22919DCK (EN = GPIO27, QOD tied to VOUT through R52 0 Ω)
             └──► SD_3V3 ──► J4 pin 4 (VDD) + R47/R48/R49 10k bus pull-ups
             │       C70 1u in, C71 10u + C72 100n out; R51 4.7k holds EN low
             │       R53 4.7k holds SD_CLK low at idle (SPI mode 0; RP2350-E9 needs <=8.2k)
             └──► R54 1k + C73 10n ──► SD_SENSE ──► GPIO28/ADC2 (rail measured, not assumed)
           J4 signal lines ──► D5 PESD3V3L4UF 4-line ESD array at the socket
           J4 pin 10 DET_A ──► R50 100k to unswitched +3V3 ──► GPIO26; pin 9 DET_B ──► GND
```

Three rails carry the whole design:

| Net | Made by | Nominal | Feeds | Absolute limit that binds |
|---|---|---|---|---|
| `BAT_P` | cell through Q1 | 3.0–4.2 V | U10 BAT/BATSNS, U14 | pack 2 A, IC −0.3 V floor |
| `SYS` | U10 NVDC system pin | 3.5–5.08 V | R36 → `VSYS` | BQ25619 SYS 7 V |
| `VSYS` | SYS minus the 20 mV shunt drop | ≈ SYS | U11 VIN, U12 VIN | both converters 5.5 V / 6 V |
| `+5V` | U11 boost | 4.99 V | 300 LEDs, 4 buffers | LED VDD 3.5–5.5 V, **≥4.5 V for 100 % spec** |
| `+3V3` | U12 buck-boost | 3.30 V | both MCUs, U13, U16 input, pull-ups | ESP32 power pins max 3.6 V |
| `SD_3V3` | U16 load switch from `+3V3` | 3.30 V, off unless GPIO27 says so | microSD VDD + the three bus pull-ups | card 2.7–3.6 V; SD spec 0.36 W in SPI mode |

---

## 2. Power budget — the constraint every connection obeys

Full-white is physically impossible: 300 LEDs × 3 channels × 5 mA preset = **4.5 A at 5 V**,
and the cell is rated **2 A** while the boost delivers about 1 A at 5 V from 3.6 V.

The arithmetic, done from the cell outward (92 % boost efficiency at 3.6 V per the TLV61070A
datasheet, 88 % used here as the worst-case figure near end-of-discharge, and ~130 mA of
always-on load on 3.3 V = 0.43 W):

| What | Cell current needed | Legal? |
|---|---|---|
| 300 LEDs full white (4.5 A @ 5 V) | ≈ 8.5 A | no — the pack's protection cuts first |
| 1.2 A @ 5 V, cell 3.7 V | ≈ 1.87 A | no headroom against a 2 A pack |
| 1.2 A @ 5 V, cell 3.0 V | ≈ 2.40 A | **no — this is the blocker the review found** |
| 0.9 A @ 5 V, cell 3.0 V | ≈ 1.84 A | over the working cap, under the pack limit |
| LEDs dark, static only (0.35 mA × 300) | ≈ 0.16 A | yes, but it is always there while 5 V is on |

Flip it round and it becomes the actual design rule. Cap the **cell** current at **1.6 A**
(80 % of the pack rating, so peaks and cold-temperature derate still fit):

| Cell voltage | 5 V budget at 1.6 A | Per LED | Fraction of full white |
|---|---|---|---|
| 4.2 V | 1.11 A | 3.7 mA | ~25 % |
| 3.7 V | 0.97 A | 3.2 mA | ~21 % |
| 3.3 V | 0.86 A | 2.9 mA | ~19 % |
| 3.0 V | 0.77 A | 2.6 mA | ~17 % |

So: **the honest ceiling is about 0.8–1.0 A on the 5 V rail, i.e. roughly 20 % white across the
whole matrix**, and it has to fall as the cell drains. Note this also means the 5 V rail can be
*fully* white over about 60 LEDs at a time, which is a useful way to think about animated
content: sparse, bright pixels are affordable; a full white screen is not.

Therefore:

1. The current sense sits in the **SYS→VSYS path (R36)**, not on the 5 V output, so the MCU
   measures exactly the current the cell must deliver, whatever the cell voltage is.
   INA226 sees `IN+` = `Power/SYS`, `IN−` = `Power/VSYS`, and its `VBUS` pin reports the loaded
   system voltage — which is also the cleanest input for the 3.0 V cutoff decision.
2. **Firmware budget rule (mandatory):** clamp total cell current to **1.6 A** using the INA226
   reading, and scale LED brightness to stay inside it. Do not clamp a fixed 5 V current — that
   is exactly what let the design exceed the pack near empty.
3. `BOOST_EN` lets firmware cut the 5 V rail completely (dark matrix ≈ 0 mA instead of 0.16 A),
   which is worth hours of runtime on an ambient display.

Runtime sanity check: 2 Ah at 1.3 A average cell current ≈ **1.5 h** of bright animation; at
0.35 A average (dim, or 5 V switched off with the MCU idling) roughly **5-6 h**. That is the
pack's limit, not the converters' — a bigger pack or a lower brightness ceiling is the only way
to move it.

Charging side, for completeness: with `PSEL` high the input limit defaults to 500 mA
(BQ25619 Table 7-1, USB SDP), which at ~93 % efficiency gives ≈ **0.63 A charge** at 3.7 V
≈ 0.3 C — about 3.5–4 h for the 2 Ah pack. Firmware may raise `IINDPM` (100 mA steps,
100 mA – 3.2 A) if it knows the source is a 2.4 A charger, and then `ICHG` up to 1.5 A.

### 2b. microSD in the budget

The SD spec caps a card in SPI mode: Table 3-6 note *7 (Section 3.9.6, Bus Speed Modes of
UHS-I Card) says *"In SPI mode, XPC is not supported and the power shall be up to 0.36 W
(100 mA at 3.6 V on VDD1)"* — so the reserve starts as an allocation, not a measured peak:

| Item | Value | Basis |
|---|---|---|
| Card rail allocation (`SD_3V3`) | 110 mA at 3.3 V (0.36 W ÷ 3.3 V) | SD Part 1 v6.00 Table 3-6 note *7 (SPI-mode power ceiling) |
| Worst case a card may *declare* | 200 mA | same spec, Table 5-11 `VDD_R/W_CURR_MAX` code 7 = 200 mA — firmware reads the CSD and re-checks the budget against it |
| Cell-side equivalent | ≈ 0.11 A at 3.7 V (the card is on the 3.3 V buck-boost, not the 5 V boost) | TPS63802 is fed from `VSYS` |
| `+3V3` total worst case | ~130 mA logic + 354 mA ESP TX burst + 110 mA card ≈ **0.59 A** | Espressif datasheet + SD spec, both allocations until measured |
| Inrush on enable | U16 is slew-controlled, so the current is set by the ramp rather than by resistance: C·dV/dt ≈ 12 µF × 2.7 mV/µs ≈ **32 mA**. Two durations matter and they are not the same number: the bare 0 → 3.3 V ramp at 2.7 mV/µs is ≈ 1.22 ms, while TI's tON (VIN = 3.6 V) is **1.75 ms typ** because it counts to the full input voltage (SRON 2.7 mV/µs, tR 1.1 ms, tON 1750 µs, §6.6) | SLVSEN5B Table 6; **§8.3.2** states TI's rise-time figures are taken with CL = **100 nF**, so applying them to 10 µF is an extrapolation — §12 step 10 measures the real curve |
| Hot-insert inrush | **cannot happen by design**: firmware raises `SD_PWR_EN` only after the detect switch has been stable, so no card is ever dropped onto a live rail | see §8 sequencing |

Table 3-6 note *6 also warns *"The actual maximum current may vary from the limit described in
this table"* — which is why §12 requires measuring the real card-rail and 3V3-rail current with
the card brands we intend to ship against, rather than trusting 110 mA.

That 0.59 A is inside the TPS63802's 2 A, and the card adds ≈ 0.36 W to a cell budget whose hard
cap is 1.6 A ≈ 5.9 W — so the microSD does not eat the LED budget, but it does have to appear in
the firmware clamp: the INA226 limit stays **1.6 A total**, and a write burst while the radio
transmits and the matrix is bright is the worst simultaneity the budget has to survive. `+3V3`
has 0.37 V of headroom above the 2.93 V supervisor trip, so the measurement in §12 step 11
(rail dip during simultaneous card write + ESP TX) is a release gate, not a nicety.

---

## 3. Power sheet

USB-C inlet, protection, charger, both rails, supervisor, gauge, monitor, and the
battery connector all live here now (J1/R5/R6 were moved off Control as requested).

#### Power sheet pin connections

| Ref | Pin | Name | Net |
|---|---|---|---|
| C20 | 1 | - | `/Power/VBUS_F` |
| C20 | 2 | - | `GND` |
| C21 | 1 | - | `/Power/VBUS_F` |
| C21 | 2 | - | `GND` |
| C22 | 1 | - | `/Power/PMID` |
| C22 | 2 | - | `GND` |
| C23 | 1 | - | `/Power/PMID` |
| C23 | 2 | - | `GND` |
| C24 | 1 | - | `/Power/PMID` |
| C24 | 2 | - | `GND` |
| C25 | 1 | - | `/Power/BTST` |
| C25 | 2 | - | `/Power/SW_CHG` |
| C26 | 1 | - | `/Power/REGN` |
| C26 | 2 | - | `GND` |
| C27 | 1 | - | `/Power/SYS` |
| C27 | 2 | - | `GND` |
| C28 | 1 | - | `/Power/BAT_P` |
| C28 | 2 | - | `GND` |
| C29 | 1 | - | `/Power/SYS` |
| C29 | 2 | - | `GND` |
| C30 | 1 | - | `/Power/BAT_P` |
| C30 | 2 | - | `GND` |
| C31 | 1 | - | `/Power/VSYS` |
| C31 | 2 | - | `GND` |
| C32 | 1 | - | `/Power/TS` |
| C32 | 2 | - | `GND` |
| C33 | 1 | - | `/Power/QON` |
| C33 | 2 | - | `GND` |
| C34 | 1 | - | `/Power/VSYS` |
| C34 | 2 | - | `GND` |
| C35 | 1 | - | `/Power/VSYS` |
| C35 | 2 | - | `GND` |
| C36 | 1 | - | `+5V` |
| C36 | 2 | - | `GND` |
| C37 | 1 | - | `+5V` |
| C37 | 2 | - | `GND` |
| C38 | 1 | - | `/Power/VSYS` |
| C38 | 2 | - | `GND` |
| C39 | 1 | - | `/Power/VSYS` |
| C39 | 2 | - | `GND` |
| C40 | 1 | - | `+3V3` |
| C40 | 2 | - | `GND` |
| C41 | 1 | - | `+3V3` |
| C41 | 2 | - | `GND` |
| C42 | 1 | - | `+3V3` |
| C42 | 2 | - | `GND` |
| C43 | 1 | - | `/Power/BATG_VDD` |
| C43 | 2 | - | `GND` |
| C44 | 1 | - | `/Power/ISNS_P` |
| C44 | 2 | - | `/Power/ISNS_N` |
| C45 | 1 | - | `+3V3` |
| C45 | 2 | - | `GND` |
| C46 | 1 | - | `+5V` |
| C46 | 2 | - | `GND` |
| C47 | 1 | - | `BOOST_EN` |
| C47 | 2 | - | `GND` |
| D1 | 1 | K | `/Power/STAT` |
| D1 | 2 | A | `/Power/LED_A` |
| D2 | 1 | A1 | `/Power/VBUS_F` |
| D2 | 2 | A2 | `GND` |
| D3 | 1 | I/O1 | `USB_DP` |
| D3 | 2 | GND | `GND` |
| D3 | 3 | I/O2 | `USB_DM` |
| D3 | 4 | I/O2 | `USB_DM` |
| D3 | 5 | VBUS | `/Power/VBUS` |
| D3 | 6 | I/O1 | `USB_DP` |
| D6 | 1 | A | `/Power/GATE` |
| D6 | 2 | NC | *(no connect)* |
| D6 | 3 | K | `/Power/BAT_P` |
| F1 | 1 | - | `/Power/VBUS` |
| F1 | 2 | - | `/Power/VBUS_F` |
| J1 | A1 | GND | `GND` |
| J1 | A4 | VBUS | `/Power/VBUS` |
| J1 | A5 | CC1 | `/Power/CC1` |
| J1 | A6 | D+ | `USB_DP` |
| J1 | A7 | D- | `USB_DM` |
| J1 | A9 | VBUS | `/Power/VBUS` |
| J1 | A12 | GND | `GND` |
| J1 | B1 | GND | `GND` |
| J1 | B4 | VBUS | `/Power/VBUS` |
| J1 | B5 | CC2 | `/Power/CC2` |
| J1 | B6 | D+ | `USB_DP` |
| J1 | B7 | D- | `USB_DM` |
| J1 | B9 | VBUS | `/Power/VBUS` |
| J1 | B12 | GND | `GND` |
| J1 | SH | SHIELD | `GND` |
| J2 | 1 | Pin_1 | `/Power/BAT_RAW` |
| J2 | 2 | Pin_2 | `GND` |
| L2 | 1 | 1 | `/Power/SW_CHG` |
| L2 | 2 | 2 | `/Power/SYS` |
| L3 | 1 | 1 | `/Power/VSYS` |
| L3 | 2 | 2 | `/Power/SW_BOOST` |
| L4 | 1 | 1 | `/Power/SW_BB1` |
| L4 | 2 | 2 | `/Power/SW_BB2` |
| Q1 | 1 | G | `/Power/GATE` |
| Q1 | 2 | S | `/Power/BAT_P` |
| Q1 | 3 | D | `/Power/BAT_RAW` |
| R5 | 1 | - | `/Power/CC1` |
| R5 | 2 | - | `GND` |
| R6 | 1 | - | `/Power/CC2` |
| R6 | 2 | - | `GND` |
| R20 | 1 | - | `/Power/REGN` |
| R20 | 2 | - | `/Power/TS` |
| R21 | 1 | - | `/Power/TS` |
| R21 | 2 | - | `GND` |
| R22 | 1 | - | `+3V3` |
| R22 | 2 | - | `CHG_INT` |
| R23 | 1 | - | `/Power/REGN` |
| R23 | 2 | - | `/Power/PMID_GOOD` |
| R24 | 1 | - | `/Power/REGN` |
| R24 | 2 | - | `/Power/LED_A` |
| R25 | 1 | - | `/Power/VBUS_F` |
| R25 | 2 | - | `/Power/PSEL` |
| R26 | 1 | - | `/Power/GATE` |
| R26 | 2 | - | `GND` |
| R28 | 1 | - | `+5V` |
| R28 | 2 | - | `/Power/5V_FB` |
| R29 | 1 | - | `/Power/5V_FB` |
| R29 | 2 | - | `GND` |
| R30 | 1 | - | `+3V3` |
| R30 | 2 | - | `/Power/3V3_FB` |
| R31 | 1 | - | `/Power/3V3_FB` |
| R31 | 2 | - | `GND` |
| R32 | 1 | - | `+3V3` |
| R32 | 2 | - | `PWR_GOOD` |
| R34 | 1 | - | `/Power/BAT_P` |
| R34 | 2 | - | `/Power/BATG_VDD` |
| R35 | 1 | - | `+3V3` |
| R35 | 2 | - | `BAT_ALRT` |
| R36 | 1 | - | `/Power/SYS` |
| R36 | 2 | - | `/Power/VSYS` |
| R37 | 1 | - | `/Power/SYS` |
| R37 | 2 | - | `/Power/ISNS_P` |
| R38 | 1 | - | `/Power/VSYS` |
| R38 | 2 | - | `/Power/ISNS_N` |
| R39 | 1 | - | `+3V3` |
| R39 | 2 | - | `SDA` |
| R40 | 1 | - | `+3V3` |
| R40 | 2 | - | `SCL` |
| R46 | 1 | - | `+3V3` |
| R46 | 2 | - | `BOOST_EN` |
| SW1 | 1 | 1 | `/Power/QON` |
| SW1 | 2 | 2 | `GND` |
| U10 | 1 | VAC | `/Power/VBUS_F` |
| U10 | 2 | PSEL | `/Power/PSEL` |
| U10 | 3 | PMID_GOOD | `/Power/PMID_GOOD` |
| U10 | 4 | STAT | `/Power/STAT` |
| U10 | 5 | SCL | `SCL` |
| U10 | 6 | SDA | `SDA` |
| U10 | 7 | INT | `CHG_INT` |
| U10 | 8 | NC | *(no connect)* |
| U10 | 9 | CE | `GND` |
| U10 | 10 | BATSNS | `/Power/BAT_P` |
| U10 | 11 | TS | `/Power/TS` |
| U10 | 12 | QON | `/Power/QON` |
| U10 | 13 | BAT | `/Power/BAT_P` |
| U10 | 14 | BAT | `/Power/BAT_P` |
| U10 | 15 | SYS | `/Power/SYS` |
| U10 | 16 | SYS | `/Power/SYS` |
| U10 | 17 | GND | `GND` |
| U10 | 18 | GND | `GND` |
| U10 | 19 | SW | `/Power/SW_CHG` |
| U10 | 20 | SW | `/Power/SW_CHG` |
| U10 | 21 | BTST | `/Power/BTST` |
| U10 | 22 | REGN | `/Power/REGN` |
| U10 | 23 | PMID | `/Power/PMID` |
| U10 | 24 | VBUS | `/Power/VBUS_F` |
| U10 | 25 | EP | `GND` |
| U11 | 1 | SW | `/Power/SW_BOOST` |
| U11 | 2 | GND | `GND` |
| U11 | 3 | EN | `BOOST_EN` |
| U11 | 4 | FB | `/Power/5V_FB` |
| U11 | 5 | VOUT | `+5V` |
| U11 | 6 | VIN | `/Power/VSYS` |
| U12 | 1 | EN | `/Power/VSYS` |
| U12 | 2 | MODE | `GND` |
| U12 | 3 | AGND | `GND` |
| U12 | 4 | FB | `/Power/3V3_FB` |
| U12 | 5 | PG | `PWR_GOOD` |
| U12 | 6 | VOUT | `+3V3` |
| U12 | 7 | L2 | `/Power/SW_BB2` |
| U12 | 8 | GND | `GND` |
| U12 | 9 | L1 | `/Power/SW_BB1` |
| U12 | 10 | VIN | `/Power/VSYS` |
| U13 | 1 | CT | `GND` |
| U13 | 2 | GND | `GND` |
| U13 | 3 | MR | `+3V3` |
| U13 | 4 | RESET | `RESET` |
| U13 | 5 | VDD | `+3V3` |
| U14 | 1 | CTG | `GND` |
| U14 | 2 | CELL | `/Power/BAT_P` |
| U14 | 3 | VDD | `/Power/BATG_VDD` |
| U14 | 4 | GND | `GND` |
| U14 | 5 | ALRT | `BAT_ALRT` |
| U14 | 6 | QSTRT | `GND` |
| U14 | 7 | SCL | `SCL` |
| U14 | 8 | SDA | `SDA` |
| U14 | 9 | EP | `GND` |
| U15 | 1 | A1 | `GND` |
| U15 | 2 | A0 | `GND` |
| U15 | 3 | ALERT | *(no connect)* |
| U15 | 4 | SDA | `SDA` |
| U15 | 5 | SCL | `SCL` |
| U15 | 6 | VS | `+3V3` |
| U15 | 7 | GND | `GND` |
| U15 | 8 | VBUS | `/Power/VSYS` |
| U15 | 9 | IN- | `/Power/ISNS_N` |
| U15 | 10 | IN+ | `/Power/ISNS_P` |

## 4. Control sheet

RP2354A minimum system (2 MB of QSPI NOR is stacked inside the package; the QSPI
data/clock pins are deliberately open), microSD slot (`J4` + `U16` + `D5` +
`R47`–`R54` + `C70`–`C73`, see §4b), ESP32-C6 minimum system (40 MHz crystal is
**compulsory**), level shifters, temperature sense, buttons, debug header.

#### Control sheet pin connections

| Ref | Pin | Name | Net |
|---|---|---|---|
| ANT1 | 1 | A | `/Control/ANT_FEED` |
| C1 | 1 | - | `+5V` |
| C1 | 2 | - | `GND` |
| C2 | 1 | - | `+5V` |
| C2 | 2 | - | `GND` |
| C3 | 1 | - | `+5V` |
| C3 | 2 | - | `GND` |
| C4 | 1 | - | `+5V` |
| C4 | 2 | - | `GND` |
| C5 | 1 | - | `/Control/ADC_TEMP` |
| C5 | 2 | - | `GND` |
| C6 | 1 | - | `+3V3` |
| C6 | 2 | - | `GND` |
| C7 | 1 | - | `+3V3` |
| C7 | 2 | - | `GND` |
| C8 | 1 | - | `/Control/DVDD` |
| C8 | 2 | - | `GND` |
| C9 | 1 | - | `+3V3` |
| C9 | 2 | - | `GND` |
| C10 | 1 | - | `+3V3` |
| C10 | 2 | - | `GND` |
| C11 | 1 | - | `+3V3` |
| C11 | 2 | - | `GND` |
| C12 | 1 | - | `/Control/DVDD` |
| C12 | 2 | - | `GND` |
| C14 | 1 | - | `/Control/XIN` |
| C14 | 2 | - | `GND` |
| C15 | 1 | - | `/Control/XOUT_R` |
| C15 | 2 | - | `GND` |
| C16 | 1 | - | `+3V3` |
| C16 | 2 | - | `GND` |
| C17 | 1 | - | `+3V3` |
| C17 | 2 | - | `GND` |
| C18 | 1 | - | `+3V3` |
| C18 | 2 | - | `GND` |
| C19 | 1 | - | `+3V3` |
| C19 | 2 | - | `GND` |
| C48 | 1 | - | `+3V3` |
| C48 | 2 | - | `GND` |
| C49 | 1 | - | `+3V3` |
| C49 | 2 | - | `GND` |
| C50 | 1 | - | `+3V3` |
| C50 | 2 | - | `GND` |
| C51 | 1 | - | `+3V3` |
| C51 | 2 | - | `GND` |
| C52 | 1 | - | `/Control/DVDD` |
| C52 | 2 | - | `GND` |
| C53 | 1 | - | `/Control/VREG_AVDD` |
| C53 | 2 | - | `GND` |
| C54 | 1 | - | `RESET` |
| C54 | 2 | - | `GND` |
| C56 | 1 | - | `+3V3` |
| C56 | 2 | - | `GND` |
| C57 | 1 | - | `/Control/ESP_EN` |
| C57 | 2 | - | `GND` |
| C58 | 1 | - | `/Control/3V3A` |
| C58 | 2 | - | `GND` |
| C59 | 1 | - | `/Control/3V3A` |
| C59 | 2 | - | `GND` |
| C60 | 1 | - | `/Control/3V3A` |
| C60 | 2 | - | `GND` |
| C61 | 1 | - | `/Control/3V3A` |
| C61 | 2 | - | `GND` |
| C62 | 1 | - | `/Control/3V3A` |
| C62 | 2 | - | `GND` |
| C63 | 1 | - | `/Control/3V3A` |
| C63 | 2 | - | `GND` |
| C64 | 1 | - | `+3V3` |
| C64 | 2 | - | `GND` |
| C65 | 1 | - | `+3V3` |
| C65 | 2 | - | `GND` |
| C66 | 1 | - | `/Control/X2_P2` |
| C66 | 2 | - | `GND` |
| C67 | 1 | - | `/Control/X2_N` |
| C67 | 2 | - | `GND` |
| C68 | 1 | - | `/Control/ANT` |
| C68 | 2 | - | `GND` |
| C69 | 1 | - | `/Control/RF_OUT` |
| C69 | 2 | - | `GND` |
| C70 | 1 | - | `+3V3` |
| C70 | 2 | - | `GND` |
| C71 | 1 | - | `/Control/SD_3V3` |
| C71 | 2 | - | `GND` |
| C72 | 1 | - | `/Control/SD_3V3` |
| C72 | 2 | - | `GND` |
| C73 | 1 | - | `/Control/SD_SENSE` |
| C73 | 2 | - | `GND` |
| D4 | 1 | K | `RESET` |
| D4 | 2 | A | `/Control/ESP_EN` |
| D5 | 1 | K1 | `/Control/SD_CLK` |
| D5 | 2 | A | `GND` |
| D5 | 3 | K2 | `/Control/SD_CMD` |
| D5 | 4 | K3 | `/Control/SD_DAT0` |
| D5 | 5 | A | `GND` |
| D5 | 6 | K4 | `/Control/SD_CS` |
| FB1 | 1 | - | `+3V3` |
| FB1 | 2 | - | `/Control/3V3A` |
| J3 | 1 | Pin_1 | `+3V3` |
| J3 | 2 | Pin_2 | `/Control/SWDIO` |
| J3 | 3 | Pin_3 | `/Control/SWCLK` |
| J3 | 4 | Pin_4 | `GND` |
| J4 | 1 | DAT2 | *(no connect)* |
| J4 | 2 | DAT3/CD | `/Control/SD_CS` |
| J4 | 3 | CMD | `/Control/SD_CMD` |
| J4 | 4 | VDD | `/Control/SD_3V3` |
| J4 | 5 | CLK | `/Control/SD_CLK` |
| J4 | 6 | VSS | `GND` |
| J4 | 7 | DAT0 | `/Control/SD_DAT0` |
| J4 | 8 | DAT1 | *(no connect)* |
| J4 | 9 | DET_B | `GND` |
| J4 | 10 | DET_A | `/Control/SD_CD` |
| J4 | SH | SHIELD | `GND` |
| L1 | 1 | 1 | `/Control/LX_SW` |
| L1 | 2 | 2 | `/Control/DVDD` |
| L5 | 1 | 1 | `/Control/X2_P` |
| L5 | 2 | 2 | `/Control/X2_P2` |
| L6 | 1 | 1 | `/Control/ANT` |
| L6 | 2 | 2 | `/Control/RF_OUT` |
| R1 | 1 | - | `/Control/LED0_BUF` |
| R1 | 2 | - | `MATRIX_DIN1` |
| R2 | 1 | - | `/Control/LED1_BUF` |
| R2 | 2 | - | `MATRIX_DIN2` |
| R3 | 1 | - | `/Control/LED2_BUF` |
| R3 | 2 | - | `MATRIX_DIN3` |
| R4 | 1 | - | `/Control/LED3_BUF` |
| R4 | 2 | - | `MATRIX_DIN4` |
| R9 | 1 | - | `+3V3` |
| R9 | 2 | - | `/Control/VREG_AVDD` |
| R10 | 1 | - | `+3V3` |
| R10 | 2 | - | `RESET` |
| R11 | 1 | - | `/Control/XOUT` |
| R11 | 2 | - | `/Control/XOUT_R` |
| R12 | 1 | - | `/Control/TMP_OUT` |
| R12 | 2 | - | `/Control/ADC_TEMP` |
| R13 | 1 | - | `+3V3` |
| R13 | 2 | - | `/Control/QSPI_SS` |
| R14 | 1 | - | `+3V3` |
| R14 | 2 | - | `/Control/ESP_EN` |
| R15 | 1 | - | `+3V3` |
| R15 | 2 | - | `/Control/ESP_BOOT` |
| R16 | 1 | - | `/Control/ESP_TX_R` |
| R16 | 2 | - | `/Control/ESP_TX` |
| R17 | 1 | - | `/Control/RF_OUT` |
| R17 | 2 | - | `/Control/ANT_FEED` |
| R47 | 1 | - | `/Control/SD_3V3` |
| R47 | 2 | - | `/Control/SD_CS` |
| R48 | 1 | - | `/Control/SD_3V3` |
| R48 | 2 | - | `/Control/SD_CMD` |
| R49 | 1 | - | `/Control/SD_3V3` |
| R49 | 2 | - | `/Control/SD_DAT0` |
| R50 | 1 | - | `+3V3` |
| R50 | 2 | - | `/Control/SD_CD` |
| R51 | 1 | - | `/Control/SD_PWR_EN` |
| R51 | 2 | - | `GND` |
| R52 | 1 | - | `/Control/SD_3V3` |
| R52 | 2 | - | `Net-(U16-QOD)` |
| R53 | 1 | - | `/Control/SD_CLK` |
| R53 | 2 | - | `GND` |
| R54 | 1 | - | `/Control/SD_3V3` |
| R54 | 2 | - | `/Control/SD_SENSE` |
| R55 | 1 | - | `Net-(U2-GPIO8)` |
| R55 | 2 | - | `+3V3` |
| SW2 | 1 | 1 | `RESET` |
| SW2 | 2 | 2 | `GND` |
| SW3 | 1 | 1 | `/Control/QSPI_SS` |
| SW3 | 2 | 2 | `GND` |
| U1 | 1 | IOVDD | `+3V3` |
| U1 | 2 | GPIO0 | *(no connect)* |
| U1 | 3 | GPIO1 | *(no connect)* |
| U1 | 4 | GPIO2 | `SDA` |
| U1 | 5 | GPIO3 | `SCL` |
| U1 | 6 | DVDD | `/Control/DVDD` |
| U1 | 7 | GPIO4 | `/Control/ESP_RX` |
| U1 | 8 | GPIO5 | `/Control/ESP_TX` |
| U1 | 9 | GPIO6 | `/Control/ESP_EN` |
| U1 | 10 | GPIO7 | `/Control/ESP_BOOT` |
| U1 | 11 | IOVDD | `+3V3` |
| U1 | 12 | GPIO8 | `CHG_INT` |
| U1 | 13 | GPIO9 | `BAT_ALRT` |
| U1 | 14 | GPIO10 | `PWR_GOOD` |
| U1 | 15 | GPIO11 | `BOOST_EN` |
| U1 | 16 | GPIO12 | *(no connect)* |
| U1 | 17 | GPIO13 | *(no connect)* |
| U1 | 18 | GPIO14 | *(no connect)* |
| U1 | 19 | GPIO15 | *(no connect)* |
| U1 | 20 | IOVDD | `+3V3` |
| U1 | 21 | XIN | `/Control/XIN` |
| U1 | 22 | XOUT | `/Control/XOUT` |
| U1 | 23 | DVDD | `/Control/DVDD` |
| U1 | 24 | SWCLK | `/Control/SWCLK` |
| U1 | 25 | SWDIO | `/Control/SWDIO` |
| U1 | 26 | RUN | `RESET` |
| U1 | 27 | GPIO16 | `/Control/LED0` |
| U1 | 28 | GPIO17 | `/Control/LED1` |
| U1 | 29 | GPIO18 | `/Control/LED2` |
| U1 | 30 | IOVDD | `+3V3` |
| U1 | 31 | GPIO19 | `/Control/LED3` |
| U1 | 32 | GPIO20 | `/Control/SD_DAT0` |
| U1 | 33 | GPIO21 | `/Control/SD_CS` |
| U1 | 34 | GPIO22 | `/Control/SD_CLK` |
| U1 | 35 | GPIO23 | `/Control/SD_CMD` |
| U1 | 36 | GPIO24 | *(no connect)* |
| U1 | 37 | GPIO25 | *(no connect)* |
| U1 | 38 | IOVDD | `+3V3` |
| U1 | 39 | DVDD | `/Control/DVDD` |
| U1 | 40 | GPIO26/ADC0 | `/Control/SD_CD` |
| U1 | 41 | GPIO27/ADC1 | `/Control/SD_PWR_EN` |
| U1 | 42 | GPIO28/ADC2 | `/Control/SD_SENSE` |
| U1 | 43 | GPIO29/ADC3 | `/Control/ADC_TEMP` |
| U1 | 44 | ADC_AVDD | `+3V3` |
| U1 | 45 | IOVDD | `+3V3` |
| U1 | 46 | VREG_AVDD | `/Control/VREG_AVDD` |
| U1 | 47 | VREG_PGND | `GND` |
| U1 | 48 | VREG_LX | `/Control/LX_SW` |
| U1 | 49 | VREG_VIN | `+3V3` |
| U1 | 50 | VREG_FB | `/Control/DVDD` |
| U1 | 51 | USB_DM | `USB_DM` |
| U1 | 52 | USB_DP | `USB_DP` |
| U1 | 53 | USB_OTP_VDD | `+3V3` |
| U1 | 54 | QSPI_IOVDD | `+3V3` |
| U1 | 55 | QSPI_SD3 | *(no connect)* |
| U1 | 56 | QSPI_SCLK | *(no connect)* |
| U1 | 57 | QSPI_SD0 | *(no connect)* |
| U1 | 58 | QSPI_SD2 | *(no connect)* |
| U1 | 59 | QSPI_SD1 | *(no connect)* |
| U1 | 60 | ~{QSPI_SS} | `/Control/QSPI_SS` |
| U1 | 61 | GND | `GND` |
| U2 | 1 | ANT | `/Control/ANT` |
| U2 | 2 | VDDA3P3 | `/Control/3V3A` |
| U2 | 3 | VDDA3P3 | `/Control/3V3A` |
| U2 | 4 | CHIP_PU | `/Control/ESP_EN` |
| U2 | 5 | VDDPST1 | `+3V3` |
| U2 | 6 | XTAL_32K_P | *(no connect)* |
| U2 | 7 | XTAL_32K_N | *(no connect)* |
| U2 | 8 | GPIO2 | *(no connect)* |
| U2 | 9 | GPIO3 | *(no connect)* |
| U2 | 10 | MTMS | *(no connect)* |
| U2 | 11 | MTDI | *(no connect)* |
| U2 | 12 | MTCK | *(no connect)* |
| U2 | 13 | MTDO | *(no connect)* |
| U2 | 14 | GPIO8 | `Net-(U2-GPIO8)` |
| U2 | 15 | GPIO9 | `/Control/ESP_BOOT` |
| U2 | 16 | GPIO12 | *(no connect)* |
| U2 | 17 | GPIO13 | *(no connect)* |
| U2 | 18 | GPIO14 | *(no connect)* |
| U2 | 19 | GPIO15 | *(no connect)* |
| U2 | 20 | VDDPST2 | `+3V3` |
| U2 | 21 | U0TXD | `/Control/ESP_TX_R` |
| U2 | 22 | U0RXD | `/Control/ESP_RX` |
| U2 | 23 | SDIO_CMD | *(no connect)* |
| U2 | 24 | SDIO_CLK | *(no connect)* |
| U2 | 25 | SDIO_DATA0 | *(no connect)* |
| U2 | 26 | SDIO_DATA1 | *(no connect)* |
| U2 | 27 | SDIO_DATA2 | *(no connect)* |
| U2 | 28 | SDIO_DATA3 | *(no connect)* |
| U2 | 29 | VDDA1 | `/Control/3V3A` |
| U2 | 30 | XTAL_N | `/Control/X2_N` |
| U2 | 31 | XTAL_P | `/Control/X2_P` |
| U2 | 32 | VDDA2 | `/Control/3V3A` |
| U2 | 33 | GND | `GND` |
| U3 | 1 | - | `GND` |
| U3 | 2 | - | `/Control/LED0` |
| U3 | 3 | GND | `GND` |
| U3 | 4 | - | `/Control/LED0_BUF` |
| U3 | 5 | VCC | `+5V` |
| U4 | 1 | - | `GND` |
| U4 | 2 | - | `/Control/LED1` |
| U4 | 3 | GND | `GND` |
| U4 | 4 | - | `/Control/LED1_BUF` |
| U4 | 5 | VCC | `+5V` |
| U5 | 1 | - | `GND` |
| U5 | 2 | - | `/Control/LED2` |
| U5 | 3 | GND | `GND` |
| U5 | 4 | - | `/Control/LED2_BUF` |
| U5 | 5 | VCC | `+5V` |
| U6 | 1 | - | `GND` |
| U6 | 2 | - | `/Control/LED3` |
| U6 | 3 | GND | `GND` |
| U6 | 4 | - | `/Control/LED3_BUF` |
| U6 | 5 | VCC | `+5V` |
| U8 | 1 | VDD | `+3V3` |
| U8 | 2 | VOUT | `/Control/TMP_OUT` |
| U8 | 3 | GND | `GND` |
| U16 | 1 | IN | `+3V3` |
| U16 | 2 | GND | `GND` |
| U16 | 3 | ON | `/Control/SD_PWR_EN` |
| U16 | 4 | NC | *(no connect)* |
| U16 | 5 | QOD | `Net-(U16-QOD)` |
| U16 | 6 | OUT | `/Control/SD_3V3` |
| X1 | 1 | 1 | `/Control/XIN` |
| X1 | 2 | 2 | `GND` |
| X1 | 3 | 3 | `/Control/XOUT_R` |
| X1 | 4 | 4 | `GND` |
| X2 | 1 | 1 | `/Control/X2_P2` |
| X2 | 2 | 2 | `/Control/X2_N` |

## 4b. microSD subsystem — what each part is for, and why it is this way

User data (samples, notes, Muse exports) lives on a microSD card. Program and littlefs data live
in the RP2354A's **stacked in-package 2 MB W25Q16JVWI** — datasheet §14.3: *"RP2354A and RP2354B
feature 2 MB of internal flash… a Winbond W25Q16JVWI QSPI NOR flash"*. The QSPI package pads are
open because *"The six dedicated QSPI pads on the RP2350 die (CSn, SCK and SD0 through SD3)
connect to both the internal flash die and the external package pins"* — a second die on the same
CSn would fight the internal one. `U9`/`C55` were deleted for exactly that reason (§9b).

### Parts and role

| Ref | Part | Role | Why this part |
|---|---|---|---|
| `J4` | Hirose DM3AT-SF-PEJM5 | microSD socket, 8 card contacts + pads 9/10 detection switch + shield | friction-fit (no push-push mechanism) so the card sits flush in a credit-card-thick case; switch pads are a bare SPST, they touch nothing inside the card |
| `U16` | TPS22919DCKR | high-side switch: `+3V3` → `SD_3V3`, ON from GPIO27 | datasheet SLVSEN5B: 1.6–5.5 V in, 1.5 A, 90 mΩ at 3.6 V, **controlled rise 2.7 mV/µs typ (1.75 ms turn-on at 3.6 V)**, ISC 3 A, thermal shutdown, ON VIH ≥ 1.0 V (3.3 V GPIO is legal), internal "smart" 530 kΩ pull-down on ON, shutdown current 2 nA typ |
| `R52` | 0 Ω | ties QOD (pin 5) to VOUT (pin 6) | SLVSEN5B **§8.3.3** gives exactly three configurations — QOD shorted to VOUT (discharge set by `RPD,QOD`, 24 Ω typ), QOD to VOUT through an external `RQOD` (`RDIS = RPD,QOD + RQOD`; its worked example uses 100 Ω–9.5 kΩ), or QOD floating, which leaves the output with **no** discharge path at all. **Table 2 (§8.4)** lists *"QOD pin tied to VOUT directly"* as discharging to GND through `RPD,QOD`, so a 0 Ω link is that same first option expressed as a part — and a point to lift if a card ever needs the rail left charged. **§6.6 note (1)**: *"Output may not discharge completely if QOD is not connected to VOUT"* — the failure mode this prevents, and note (2) points at the timing application section for how `RL`/`CL` move the fall time |
| `R47`–`R49` | 10 kΩ to `SD_3V3` | idle-high pull-ups on CS/DAT3, CMD, DAT0 | Espressif's SD hardware guidance requires 10 kΩ on CMD and the DAT lines in **SPI or 1-bit SD mode**; carlk3's window is 5–50 kΩ; Adafruit ships 47 kΩ at the weak end of it. The card adds its own 50 kΩ on CD/DAT3 (SD spec Table 3-1 note 3) |
| `R50` | 100 kΩ to unswitched `+3V3` | card-detect pull-up | the switch is a mechanical short to GND, so it is read on the *permanent* rail — detection works while the card rail is off. 100 kΩ is the one resistor here chosen for leakage rather than speed: with a card in, it carries 3.3 V / 100 k = 33 µA continuously |
| `R51` | 4.7 kΩ to GND | ON pulldown | hard-wires "card off" through MCU reset and bootloader; the RP2354A's own pad reset state is *pulled low* (§9.3), so off is doubly assured |
| `C70` | 1 µF | switch input bypass | SLVSEN5B layout guidance |
| `C71` + `C72` | 10 µF + 100 nF | `SD_3V3` reservoir | sized so that the discharge maths below holds; a real card adds ~1.8 µF of its own (measured publicly, not from the spec) |
| `R53` | 4.7 k to GND | SCK idle-low guarantee | SPI mode 0 idles the clock low, so the clock wants a pull-**down**, never a pull-up. At reset the pad is pulled low internally (§9.3) and the input buffer is disabled, so E9's leakage case does not apply yet; 4.7 k keeps the idle level true whatever pad state firmware leaves behind, and it is inside the 8.2 k that Appendix D.5.1 says is needed to beat the leakage. E9 is **fixed in the A3 stepping** (Appendix C.2.1: *“The pad circuit is modified to eliminate the erroneous leakage path through the input buffer”*; identify via `CHIP_ID.REVISION = 0x3`), but RP2354A stock can be A2 or A3, so the resistor stays either way — one component that does not depend on which silicon arrived |
| `R54` + `C73` | 1 k + 10 n | `SD_3V3` fed to GPIO28/ADC2 as `SD_SENSE` | firmware measures the rail instead of assuming it. τ = 1 kΩ × 10 nF = **10 µs**, against a rail crossing that takes ≈ 0.55 ms, so the filter is about **55×** quicker than the event it has to catch. The RP2350 datasheet (§12.4.3) gives 12-bit / 9.2 ENOB / 500 kS/s from an independent 48 MHz clock but **no full-scale figure**, so the code-vs-volt relationship is calibrated on the bench (§12 step 10) rather than computed here; 9.2 ENOB over a ~3 V span is a few millivolts, which is far finer than the 0.5 V decision. A bare power-out into a bidirectional pin is what KiCad's pin_to_pin check flagged, and the series part is the honest fix rather than a suppressed warning |
| `D5` | PESD3V3L4UF,115 | 4-line ESD array, one channel per signal line | Nexperia: 3.3 V working, low capacitance, VCL = 12 V, Ipp = 3 A (8/20 µs), IEC 61000-4-2 level 4, 20 kV ESD, listed application includes SIM/microSD sockets |

### Bus: 1-bit SPI, deliberately not SDIO

| Signal | Card pad | RP2354A | Function (datasheet Table 677) |
|---|---|---|---|
| `SD_CLK` | 5 CLK | GPIO22 | **SPI0 SCK** |
| `SD_CMD` | 3 CMD | GPIO23 | **SPI0 TX** |
| `SD_DAT0` | 7 DAT0 | GPIO20 | **SPI0 RX** |
| `SD_CS` | 2 DAT3/CD | GPIO21 | GPIO/SIO — *not* SPI0 CSn |
| `SD_CD` | 9/10 switch | GPIO26 | SIO input |
| `SD_PWR_EN` | — | GPIO27 | SIO output → `U16` ON |

GPIO20/22/23 are the SPI0 hardware set, so CLK/MOSI/MISO run on the peripheral with DMA. **CS is a
plain GPIO on purpose**: the PL022 in this chip pulses its hardware `SSPFSSOUT` high between data
words on back-to-back transfers (datasheet §12.3.4: *"in the case of continuous back-to-back
transmissions, the SSPFSSOUT signal pulse HIGH between each data word transfer"*), and an SD card
counts byte boundaries from CS assertion, so CS must stay low across a whole command/response.
GPIO21 happens to be SPI0 CSn, and its mux simply is not used.

**Clock.** SPI bit rate = `clk_peri / (CPSDVSR × (1 + SCR))`, CPSDVSR an even 2–254 and SCR 0–255
(datasheet §12.3.4.6.1); `clk_peri` runs 12–150 MHz and by default attaches directly to `clk_sys`
(§12.3.3.3). One firmware consequence follows straight from the derivation: the bit rate is divided
from `clk_peri` itself, so any power-managing switch of the `clk_peri` mux moves the SD clock with
it — attaching it to the 48 MHz USB PLL turns CPSDVSR 2 / SCR 2 from 20.83 MHz into 12 MHz.
Recompute the divisor on every clock-tree change, or leave `clk_peri` on `clk_sys` while a card is
mounted. And PL022 will not accept divisor edits while enabled: change `CPSDVSR`/`SCR` only with
`SSE = 0`, between transactions, CS high and SCK idle — the scope check for runt pulses at the
switch sits with §12 step 14. Choose divisors that land **at or under 20.83 MHz**: `clk_peri` 125 MHz with CPSDVSR 2,
SCR 2 gives 20.83 MHz; `clk_peri` 150 MHz with CPSDVSR 2, SCR 3 gives 18.75 MHz (SCR 2 there is
exactly 25 MHz, which leaves no margin on an interface already at its stated limit). Init runs at
≤ 400 kHz.

The limit being respected is Default Speed's: §5.3.2 says TRAN_SPEED *"shall be always
0_0110_010b (032h) which is equal to 25 MHz — the mandatory maximum operating frequency of SD Memory
Card"*, and §7.7/§7.8 make SPI-mode bus conditions and timing *"identical to SD mode"*. High-Speed
(50 MHz) is not forbidden here — §7.2.14 says High-Speed mode is *"Same as SD mode"* and the SPI
command table lists CMD6 — but reaching it takes a CMD6 function switch plus a 50 MHz single-ended
clock into a mechanical socket with 10 k pull-ups and no termination, on a bus whose requirement is
1 MB/s. U-till therefore stays inside Default Speed, below 25 MHz, and never claims HS. That is also
how the reference stack's 31.25 MHz should be read: neither Default Speed's 25 MHz nor High-Speed's
50 MHz, i.e. between two documented timings rather than inside one.

**Throughput, honestly.** At 20.83 MHz the wire carries 20.83 / 8 = **2.60 MB/s** (2.48 MiB/s) and no
more, so the figures usually quoted from the reference stack — 2.92 MiB/s write, 2.75 MiB/s read —
cannot be at our clock: its `exp_mod_A_SPI.hw_config.c` sets `.baud_rate = 125 MHz / 4` =
**31.25 MHz**, and its own README calls 31.5 MHz "pretty demanding electrically". Those numbers
imply about 78 % wire efficiency on writes and 74 % on reads, which at our compliant clock predicts
**≈ 2.0 MB/s written, ≈ 1.9 MB/s read** against a 1 MB/s requirement. That is a prediction built
from somebody else's card at a clock we are not using, so §12 step 14 owns the claim rather than
this paragraph. What does carry over is the latency shape: the same project's bench logs SPI write
chunks averaging ≈ 20 ms with a 31 ms worst case, i.e. card-internal busy dominates and the bus is
not the bottleneck. A four-track 44.1 kHz 16-bit capture needs 0.35 MB/s, so a RAM buffer covering
roughly 35–50 ms of audio absorbs the worst published stall, and our own histogram gets measured.

Two arithmetic traps are written down here so they do not get "fixed" back in later. First, a
review round asserted that τ = 1 kΩ × 10 nF is 10 ms and therefore too slow to follow the
discharge; it is 10 µs, about 26× inside the ≈ 265 µs that a 0.55 ms crossing tolerates, so the
sense chain stands and the slip was the reviewer's. Second, the same round produced an "expected
throughput" by dividing the reference stack's **binary** MiB/s figure by their **decimal** wire
ceiling, which inflates efficiency by about 5 % and can even come out above 100 %; the numbers
above keep both sides in decimal bytes.

**4-bit SDIO was given up consciously.** The PIO SDIO driver needs six GPIOs with the four data
lines *consecutive* and CLK at `D0 − 2`; that pin shape and the SPI0 hardware set on GPIO20–23
cannot both be true, and card pads 1/8 (DAT1/DAT2) are left unconnected on `J4`. If 4-bit ever
becomes a requirement it is a board revision, not a firmware switch.

### Why the bus pull-ups are 10 kΩ, and why the clock gets a pull-down instead

Espressif's SD hardware guidance is explicit and it covers our case: *"When an SD card is operating
in SPI mode or 1-bit SD mode, the CMD and DATA (DAT0 - DAT3) lines of the SD bus must be pulled up
by 10 kΩ."* That is not only about open-drain SD mode, so 10 kΩ is what `R47`–`R49` are. It also
sits inside carlk3's stated 5–50 kΩ window for SD bus pull-ups, and Adafruit's production
RP2040 board uses 47 kΩ at the other end of that same window — a useful data point, not a reason to
copy it. The card itself puts 50 kΩ on CD/DAT3 at power up (SD spec Table 3-1 note 3, switchable
with ACMD42, which we do not bother with because CS is driven anyway), so 10 kΩ in parallel with it
is still a soft load: driving a pulled-up line low costs 3.3 V / 10 k = 0.33 mA per line, and only
while it is low.

The clock goes the other way. The host owns SCK, SPI mode 0 (CPOL = 0, CPHA = 0 — the `SPH`/`SPO`
bits in SSPCR0, RP2350 datasheet §12.3.4) means it **idles low**, so a pull-up would fight the
required state, and a pull-down is what the spec asks for in its own words about unused lines
(§3.7.2: *"CLK (without pull-up resistor) should be driven to low"*). `R53` is 4.7 kΩ rather than
the 100 k I first reached for, because erratum RP2350-E9 is specific about what actually defeats the
pad: with the input buffer enabled and the pad sitting between VIL and VIH, leakage of roughly
120 µA can hold the pin near 2.2 V, *"The pad pull-down (if enabled) is significantly weaker than
the leakage current in this state"*, and only *"a low impedance source of 8.2 kΩ or less"* wins.
A 100 k pull-down would have cited that erratum while being twelve times too weak to satisfy it.
To be precise about scope: E9 needs the input enable on, and §9.3 says Bank 0 pads come up with the
input buffer disabled and pulled low — so at reset, in the bootloader and while the card rail is
off, SCK is low without any part. `R53` exists so the idle level does not depend on which pad state
firmware happens to leave behind, and it costs the driver 0.70 mA, which even the datasheet's
2 mA drive setting handles.

Rise-time sanity: socket + card + trace load is tens of pF, so 10 kΩ × 40 pF is a ~0.4 µs RC,
against a 48 ns bit time at 20.83 MHz. During a transfer the lines are driven push-pull (SD spec
Table 3-1 types the SPI pins `CS` input, `DI` input and `DO` O/PP), so the resistor only decides how
fast a released line — typically DAT0 after a busy period — comes back up. The host polls that, so a
few hundred nanoseconds of extra rise costs a poll byte at worst.

### Two spec obligations we can satisfy trivially, but must

* Table 3-1 note 2: *"The Host shall keep its own DAT1-DAT3 lines in input mode... while they are
  not used."* On this board DAT1/DAT2 are not wired at all, so there is no pin to misconfigure;
  DAT3 is CS and is driven by design.
* Table 3-1 note 3 + ACMD42: the card's 50 k CD/DAT3 pull-up doubles as its card-detection
  mechanism in SD mode. It is irrelevant to us: `J4` has its own mechanical switch on pads 9/10,
  and the detect net is pulled up on the **unswitched** `+3V3` precisely so it can be read while
  the card rail is off.
* **`SD_CD` deliberately gets no TVS.** One review asked for a second array on pads 9/10. It was
  declined after checking what those pads actually are: a reed-free mechanical switch inside the
  socket, its own terminals shorting to GND, not a path onto card contacts. A discharge that
  arrives on a card terminal never reaches them. The residual risk is an ESD gun aimed *into the
  slot* at the switch blades themselves, which §12 step 16 tests; if it survives, the decision
  stands, if it does not, a small array across `J4` 9/10 is the fix and `R50` hides nothing.

### ESD, and why it is here at all

The socket is inside a sealed case, but a user inserts a *card* that has been carried in a pocket —
the card's own terminals can arrive charged and dump straight onto the four signal pads. That is a
direct-discharge event on nets that go into the MCU, so the part goes in: `D5`, four channels, one
per line, anode (pads 2 and 5, common) to GND, placed at the socket with a short ground return.
Ordering is socket → `D5` → pull-ups → long trace → MCU, so the clamp sees the lowest-impedance
path before the bus capacitance does. No series resistor between socket and clamp.

### Power sequencing (the part that decides whether this is reliable)

| Step | Hardware fact | Firmware rule |
|---|---|---|
| card absent | switch open, `SD_CD` high through `R50` | keep `SD_PWR_EN` low; nothing on the bus is driven |
| insertion | switch closes; bounce is mechanical and undocumented for this socket | require `SD_CD` stable **10–20 ms** before acting; treat a first closure as "maybe" |
| enable | `U16` ramps `SD_3V3` at 2.7 mV/µs typ → ~1.75 ms; inrush ≈ C·dV/dt ≈ 12 µF × 2.7 mV/µs ≈ 32 mA | do not clock the card during the ramp |
| rail valid | SD spec §6.4.1.1: card ready for the first command **1 ms after VDD reaches VDD_min**; §6.4.1.4: *"Host shall wait until VDD is stable. After 1 ms VDD stable time, host provides at least 74 clocks"* | wait 1 ms after the ramp, then ≥ 74 clocks with CS high, then CMD0 |
| bus idle states | SD spec §6.4.1.5: during power down *"DAT, CMD, and CLK should be disconnected or driven to logical 0 by the host to avoid a situation that the operating current is drawn through the signal lines"* | before dropping `SD_PWR_EN`: end the transaction, CS high, **SCK low**, MOSI low or hi-Z, MISO input |
| power cycle | §6.4.1.3: VDD must be **below 0.5 V for at least 1 ms** | never assume the card forgot anything sooner than that window |
| discharge, on paper (typ only) | SLVSEN5B §8.3.3: `RDIS = RPD,QOD + RQOD = 24 Ω + 0 Ω` — TI publishes **typical only**, no min/max for `RPD,QOD`, so the predicted curve is an estimate whose spread is exactly what §12 step 17 measures, across temperature, and `tFALL = 2.2 × (RDIS ∥ RL) × CL` in µs with CL in µF. A card that is being powered down is not a load, so RL is open and `RDIS ∥ RL = 24 Ω`. Known CL = 10 µF + 100 nF, plus roughly 1.8 µF measured inside a real card ⇒ ≈ **11.9 µF**, tFALL(90→10 %) ≈ **0.63 ms**; the time to the 0.5 V threshold the spec actually cares about is ≈ **0.55 ms** | arithmetic, not evidence: a card's internal capacitance is in no datasheet, TI's own timing figures are taken with CL = 0.1 µF (§6.6 header), and §8.3.3.1 says fall times get *longer* when VIN itself is collapsing |
| discharge, in firmware | `SD_3V3` is measured on GPIO28/ADC2 through `R54`/`C73` (`SD_SENSE`) | after dropping `SD_PWR_EN`: release the bus pins to inputs first (see the power-off trap below), then sample until the rail reads below 0.5 V, hold it there ≥ 1 ms plus margin, then re-enable. A ≥ 3 ms timer stays as the fallback for a broken sense, never as the primary proof |
| reset / bootloader | `R51` 4.7 kΩ plus the chip's internal 530 kΩ smart pull-down, plus Bank 0 pads resetting "pulled low" (§9.3) | the rail is off by default; firmware must ask for the card every boot |

Why bother switching at all (Adafruit hard-wires their card): the switch buys three things this
product needs — a deterministic way to recover a wedged card (Flipper Zero's SD driver does exactly
this: `sd_init(power_reset)` drops the rail, drives the bus low, re-powers), zero card standby
current when the sampler is not in use, and a slew-controlled charge instead of a hot-plug slam.

### Back-powering, the one failure mode that hardware alone cannot fix

With `SD_3V3` off, the card's VDD is 0 V while the MCU is alive on `+3V3`. Any host output driven
high into the card pushes current through the card's input clamp diode into an unpowered rail, and
that partially powers the card and can corrupt its state. Rules, and why the rail-off default holds:

* pull-ups are on `SD_3V3`, not on `+3V3`, so they cannot feed the card when it is off;
* the only driven-high risks are SCK/MOSI/CS — firmware must leave them low or input before
  disabling, and must not drive them high before enabling;
* during MCU hardware reset the pads are high-impedance and pulled low (datasheet §9.3), and `R51`
  holds `U16` off, so a reset while the card is powered cannot present the card with a floating
  host — but a reset *does* drop the rail (via `R51`), which is a real power cycle: firmware must
  re-init the card after any supervisor trip, not assume it survived;
* the `D5` diodes are signal-to-GND only and do not offer a path into `SD_3V3`.

### Mechanical promises this section makes to the case

* card must be insertable with the board in the case: `J4` goes on a board edge, with the card
  ejection path kept clear on both sides of the PCB;
* `J4` is a friction socket — no push-push ejector, so the card sticks out and the case needs a
  slot with enough clearance for a fingernail pull;
* the battery (43.5 × 63 mm) is on the back: `J4`'s mating face and the connector's own envelope
  must not overlap the pack's footprint, and no copper or parts under the card insertion lane;
* `D5` sits between the socket and the rest of the bus, so the socket, clamp and pull-ups form one
  island — that island has to move together in the layout.



## 5. Matrix sheet — the rules instead of 300 rows

The sheet is already fully wired; the pattern is exact and repeatable.

| Item | Rule |
|---|---|
| Chains | 4 serial chains of 75, one per 5-row band of the 15 × 20 grid |
| Chain 1 | `U301 → U302 → … → U375` (band rows 0–4) |
| Chain 2 | `U376 → … → U450` (rows 5–9) |
| Chain 3 | `U451 → … → U525` (rows 10–14) |
| Chain 4 | `U526 → … → U600` (rows 15–19) |
| Chain input | `U301/U376/U451/U526` pin 4 (DI) ← hierarchical label `MATRIX_DIN1..4` (sheet pin on Matrix) ← `Control` R1–R4 330 Ω ← U3–U6 (74AHCT1G125) ← RP2354A GPIO16–19 |
| Chain output | last LED of each chain, pin 1 (DO) = **left open on purpose** |
| Supplies | every LED pin 2 = `+5V`, pin 3 = `GND` |
| Decoupling | one 100 nF X7R 0402 per LED, pin 1 across the LED's own `+5V`/`GND` stubs |
| Cap numbering | LED `U(n)` ↔ cap `C(100 + n − 301)`, i.e. U301→C100, U600→C399 |
| Bulk | C96–C99, 47 µF 1210, one at each chain's 5 V entry |

Data order inside a chain is the physical serpentine: row 0 left→right, row 1 right→left, and
so on, which is exactly how references U301…U375 are laid out, so the PCB can be routed as one
continuous daisy chain per band with no long jumps.

---

## 6. How the three sections connect to each other

Only these nets cross sheet boundaries. Everything else is local.

| Net | Driven by | Read / used by | Physical path |
|---|---|---|---|
| `+5V` | U11 VOUT (Power) | 300 LEDs + 4 buffers + C46/C96–C99 (Matrix/Control) | global power symbol; 2 oz, ≥2 mm grid on In2, stitched with vias |
| `+3V3` | U12 VOUT (Power) | U1, U2, U3 logic side? no — U1/U2/U8/U13, all pull-ups (Control/Power) | global power symbol; ≥25 mil main trace per Espressif |
| `GND` | single ground | everything | In1 unbroken under U1, U2, X1, X2, L1, L6 |
| `VBUS` | J1 VBUS pins (Power) | F1 (Power) | same sheet, no crossing |
| `USB_DP`, `USB_DM` | J1 (Power) | U1 pins 52/51 (Control) | 90 Ω ±10 % differential pair, no layer changes, ground stitching |
| `SDA`, `SCL` | U1 GPIO2/GPIO3 (Control) | U10, U14, U15 (Power) | short, < 5 pF each; pull-ups only on Power (R39/R40 10 k) |
| `RESET` | U13 RESET open-drain (Power) | U1 RUN, C54, SW2, R10 10 k, D4 (Control) | **one** pull-up, on Control; Power has none any more |
| `CHG_INT` | U10 INT (Power) | U1 GPIO8 (Control) | 10 k pull-up on Power |
| `BAT_ALRT` | U14 ALRT (Power) | U1 GPIO9 (Control) | 10 k pull-up on Power |
| `PWR_GOOD` | U12 PG (Power) | U1 GPIO10 (Control) | 100 k pull-up on Power |
| `BOOST_EN` | R46 pull-up to +3V3 (Power) | U11 EN (Power), U1 GPIO11 (Control) | MCU pulls low to kill all matrix power |
| `MATRIX_DIN1..4` | R1–R4 (Control) | U301/U376/U451/U526 DI (Matrix) | 330 Ω at the driver end, then straight to the LED |

`BAT_P`, `GATE`, `SYS`, `VSYS`, `DVDD`, `3V3A`, `QSPI_SS`, `X2_*`, `ESP_*`, `SD_*` are local to one sheet and
are listed in the tables above. `GATE` is the Q1 control node (U13 side via R26, clamped to `BAT_P` by D6
at 6.8 V class); `D4` ties the Power-sheet `RESET` to the Control-sheet `ESP_EN` so the supervisor reset also
holds the C6 in reset. `SD_SENSE` is the `SD_3V3` rail behind `R54`: `R54` pin 2, `C73` pin 1 and `U1` pin 42 — not a
power net. `SD_3V3` is local to **Control**: it exists only between `U16` OUT,
`R52`, `C71`/`C72` and `J4` pin 4 — it is not a global, on purpose, so nothing can attach to the
card rail by accident. `Net-(U16-QOD)` is the unnamed `U16` pin 5 → `R52` pin 2 link.

---

## 7. Layout rules that make the connections actually work

Wrong layout turns a correct netlist into a board that misbehaves. These come straight from the
datasheets cited in §10.

1. **BQ25619 hot loops first.** VBUS_F → PMID, SW → L2 → SYS, and the BAT/PMID capacitors form
   the highest-dI/dt loops: place the caps within 3 mm of pins 19/20/23/24, connect PMID caps to
   the PMID ground via close to pin 23, and use a continuous ground under the power stage; the
   RTW thermal pad needs at least 4 × 0.33 mm vias into In1.
2. **Shunt R36 must be Kelvin-sensed.** Route `Power/SYS` and `Power/VSYS` to R36 as separate
   copper, and take the INA226 filter network off the inner edges of the two pads — never off the
   middle of the current path. Move the sense stubs from the pad ends.
3. **TLV61070A/TPS63802**: keep SW_LX/SW nodes short, FB divider within 3 mm of the FB pin with
   its ground at the IC ground pin, and never route FB across the inductor's switching node.
4. **RP2354A SMPS**: L1 (3.3 µH) and the DVDD capacitors belong within 5 mm; VREG_FB must sense
   DVDD at the die-side capacitor, and the 1.1 V DVDD copper stays clear of the crystal.
5. **Crystals**: 12 MHz X1 and 40 MHz X2 both need an unbroken ground reference, a keep-out on
   top copper, ground stitching around the clock trace, ≥2.4 mm gap from any series part, and no
   switching-power copper underneath. Never route LED data or the boost inductor under a crystal.
6. **ESP32-C6 RF**: 50 Ω single-ended feed, no layer changes, 135° bends (or arcs), the CLCCL
   parts (C68/L6/C69/R17) in 0201 within 5 mm of pin 1 in a zigzag, the first shunt capacitor's
   ground pad with a 15 mil stub tuned to 100 Ω ±10 % in 0402+, antenna corner cleared on all
   layers, and nothing (crystal, USB, UART, boost inductor) inside the antenna keep-out.
   The antenna is a *tunable* item: expect to fit a different L/C after a bench test.
7. **Matrix power**: a +5 V / GND mesh under the 15 × 20 grid (not a single daisy-fed line), via
   fences every few LEDs, and each 100 nF on the same layer, immediately adjacent to the LED's own
   VDD/GND pads — the LED datasheet explicitly says these capacitors must not be omitted.
8. **Level shifters**: OE (pin 1) tied to ground at the pad, not at a distant via; the 330 Ω sits
   at the driver end next to the buffer; the 3.3 V input and the 5 V output of each buffer run on
   different layers where possible.
9. **4-layer stackup**: F.Cu signals+parts, In1 solid GND, In2 power (5 V mesh, 3.3 V, BAT), B.Cu
   mostly clear. USB and the crystal get a continuous reference; do not let any high-speed trace
   cross a plane split.
10. **Thermal**: Q1, U10, U11, U12, U15, L2–L4 and R36 all dissipate; keep the 5 V and 3.3 V
    converters apart so a 40 °C rise in one is not added to by the other.
11. **microSD island.** `J4`, `D5`, `R47`–`R49`, `C71`/`C72` and (tucked next to them) `R53`, `R54` + `C73` belong together at the board edge,
    with the clamp *between* the socket and the pull-ups, and the pull-ups inward of everything
    else. The four signal lines (CLK, CMD, DAT0, CS) leave that island as a group over continuous
    `In1` ground, short and un-bifurcated, with the shield tabs stitched to `In1` on their own vias
    and no daisy-chain. Keep them out of the crystal areas, away from the boost inductor and its
    switch node, and out of the ESP32-C6 antenna keep-out. CS must be a clean, unhumped edge at
    20.83 MHz: the card counts byte boundaries from CS, so a ringing CS is a corrupt command, not
    just an ugly waveform. No series resistor between `J4` and `D5`; if a revision ever needs edge
    damping it goes near the MCU, where the driver is. No copper and no parts under the card's
    insertion path, and the connector's mating face must clear the pack on the back side (§4b).

---

## 8. Firmware contract (the hardware is designed around these)

| Function | Where | Value / requirement |
|---|---|---|
| I²C bus | U1 GPIO2 = SDA, GPIO3 = SCL, 400 kHz | devices: `0x6A` U10, `0x36` U14, `0x40` U15 |
| Charge current | U10 `ICHG` (REG01[5:0]) | 20 mA/step, 0–1.5 A; **100 mA = code 5** — the 100 mA minimum you asked for is met with a whole code to spare |
| Input current limit | U10 `IINDPM` (REG04) | 100 mA steps, 100 mA–3.2 A; hardware default 500 mA via `PSEL` high |
| System minimum | U10 `VSYS_MIN` | 3.5 V typical — note `SYS` can fall toward this while charging |
| Ship mode | U10 REG07: set `BATFET_RST_VBUS` = 1, then `BATFET_DIS` (bit 5) = 1 | 7 µA cell drain **through the charger**; honest whole-board floor is higher — `U14` sits on `BAT_P`, upstream of the BATFET, so its µA-level supply (25 µA typ, MAX17048) plus D6/R26 leakage rides the cell even in ship. §12 measures the real number; wake = VBUS, or QON low for ≥0.9 s (hold the button a full second), or REG_RST |
| Temperature | U10 `TS` fixed 10 k/10 k to REGN | TI's prescribed "TS unused" configuration = **no pack temperature protection**; the 2-pin pack has no NTC |
| Fuel gauge | U14 | voltage-only ModelGauge, no current sense; SOC drifts with load — use `VCELL` (1.2 mV/LSB) for the cutoff and treat SOC as an estimate |
| Cutoff | firmware reads U15 (loaded VSYS) and U14 | force a graceful save, then ship mode at **3.00 V under load**; the pack's own 2.5 V cut is the backstop |
| Battery current clamp | U15, `CAL = 512` for 10 mΩ and 1 mA LSB | hard cap **1.6 A** out of the cell; scale LED brightness to stay inside it |
| 5 V enable | U1 GPIO11 → `BOOST_EN` | default on (R46 100 k to +3V3); **drive all four LED data pins low *before* pulling `BOOST_EN` low** — an unpowered 74AHCT1G125 will otherwise back-feed +3V3 through its input |
| microSD bus | U1 GPIO22 SCK (SPI0 SCK), GPIO23 MOSI (SPI0 TX), GPIO20 MISO (SPI0 RX), **GPIO21 CS as SIO**, GPIO26 detect, GPIO27 `SD_PWR_EN` | hardware SPI0 for the three serial lines; software CS because PL022 hardware SS pulses high between data words (§4b) |
| microSD clock | 100–400 kHz while polling ACMD41, then ≤ 20.83 MHz, Default Speed only | `clk_peri/(CPSDVSR×(1+SCR))` with an even CPSDVSR. The 25 MHz being stayed under is **Default Speed's** mandatory maximum (§5.3.2 TRAN_SPEED), and SPI timing is identical to SD (§7.7/§7.8); High-Speed 50 MHz is nominally available in SPI mode (§7.2.14) and is deliberately not attempted (§4b). §4.4 adds the polling rule: after ACMD41, either keep clocks in 100–400 kHz until ready, or stop the clock and re-poll the busy bit at **less than 50 ms intervals** |
| microSD SPI mode | CPOL/CPHA = mode 0 | datasheet §12.3.4 / SD spec §7; if a bench capture shows setup-time relief is needed at 20.83 MHz, mode 3 is the tuning knob the reference stack documents — test, do not assume |
| microSD power on | discharge already measured below 0.5 V → detect stable 10–20 ms → CS/SCK/MOSI still high-Z inputs → `SD_PWR_EN` high → wait for the ~1.75 ms ramp → wait 1 ms → take CS/SCK/MOSI out of input state, drive CS high → ≥ 74 clocks → CMD0 | SD spec §6.4.1.1 and §6.4.1.4 steps (4)/(5); CS must be high during those clocks; the bus stays high-Z while the rail ramps so nothing drives into a half-powered card |
| microSD rail sense | `SD_SENSE` = GPIO28/ADC2 (`AIN2`, §12.4.2.1 Table 1171), fed from `SD_3V3` through `R54` 1 k with `C73` 10 n | no divider, because the rail cannot exceed `+3V3` and §14.9.1 allows a pin up to IOVDD + 0.5 V. The datasheet states no full-scale value, so firmware derives the 0.5 V threshold from a **measured** calibration (rail-high code versus a meter at the pin), not from a datasheet number |
| microSD card-capacity bits | ACMD41 argument must carry **HCS=1** (bit 30) after CMD8 was answered, firmware must read **CCS** back with **CMD58** before addressing anything, and cards beyond 2 TB must be rejected with a message, never a hang | spec §4.2.3.1: *"The HCS (Host Capacity Support) bit set to 0 indicates that the host supports neither SDHC nor SDXC Card"* — with HCS=0 a modern card simply never leaves idle, and SDHC/SDXC use *block* addressing while SDSC uses byte addressing (§4.1 capacity notes: *"SDHC and SDXC use the 32-bit argument of memory access commands as block address format… SDSC uses… byte address format"*, fixed 512-byte blocks regardless of CMD16). A 64 GB card on a missing bit-30 looks exactly like a dead socket. The ceiling this host can address at all is 2 TB: 32-bit block addresses × 512 B = 2 TiB, and the simplified spec v6.00 defines capacity only *"up to 2 TB"* (§3.3) with no SDUC terminology inside it — an SDUC card is out of scope, so the §12 card matrix ends at the largest card we can buy and init must fail **cleanly** above it |
| microSD write path | multi-block **CMD25** streaming, not per-sector CMD24 with busy-poll; consider ACMD23 pre-erase on cards that support it | the ≈ 2.0 MB/s prediction in §4b is a *streaming* figure. A single-block write costs CMD24 + response + token + 512 B + CRC16 + a full card program wait per sector — on slow TLC cards that is 1–4 ms of dead bus per 512 B, which lands at 0.1–0.5 MB/s and **misses the 1 MB/s requirement even though the wire is capable**. The spec's own §4.4 discusses pausing the clock between the two halves of a block precisely because per-block busy time dominates. §12 step 14 must report which path produced the number |
| microSD data CRC | enable **CMD59** (CRC ON for data transfers) unless a measured card matrix proves it worthless | the product requirement is reliability over speed; CRC16 on every data block is ~0.4 % bus overhead and converts a flaky contact from silent corruption into a retryable error. (SPI mode starts with CRC checking off; CMD0/CMD8 use their fixed CRCs regardless — already handled in init) |
| microSD retry bounds | every command, busy wait and ACMD41 poll needs a bounded count and a timeout; on exhaustion, unmount, mark the volume absent and surface it — do not loop | the reference stack makes its timeouts configurable for exactly this reason, and an unbounded poll on a card that has been yanked mid-write is how a sampler turns into a frozen UI |
| microSD rail-sense rules | the discharge check runs on **every** enable path, including the one after a supervisor reset or a brownout that cut the rail without warning, plus **consecutive** reads below the calibrated threshold before declaring the rail discharged, and hysteresis between the "discharged" and "present" decisions | one sample is not a measurement: 9.2 ENOB over a ~3 V span is a few millimetres of noise floor per code group, and the crossing being judged is a 0.5 V line, not a value to be read precisely. Hysteresis also stops the poll loop oscillating around the threshold while the rail is decaying |
| microSD power off | finish the transaction → wait for DAT0 released → **CS high → SCK low → MOSI low → `SD_PWR_EN` low → then immediately release CS, SCK and MOSI to high-impedance inputs** → sample `SD_SENSE` until it reads below 0.5 V and keep it there **for a 10 ms off-hold** before any re-enable — 1 ms is the spec floor (§6.4.1.3 *"(2) Duration shall be at least 1ms"*), and ≥ 10 ms is common host practice because some cards are crankier than the floor (at the predicted 0.55 ms crossing the whole cycle is ≈ 11.5 ms, so the margin costs nothing the user can feel) |
| microSD power-off trap, and why it is a contract | CS may go high **before** the rail drops, but must never be left *driving* high after it. GPIO21 held high into an unpowered card pushes the pad's current through the card's DAT3 clamp diode onto card VDD — SD spec §6.4.1.5 forbids exactly this: *"During power down, DAT, CMD, and CLK should be disconnected or driven to logical 0 by the host to avoid a situation that the operating current is drawn through the signal lines"*. With a 12 mA pad against `RPD,QOD` = 24 Ω that is tens of milliamps through an ESD structure, indefinitely, and it also corrupts the very discharge measurement this section relies on | SD spec §6.4.1.3 (VDD < 0.5 V ≥ 1 ms) and §6.4.1.5 (no current sunk through the signal lines) |
| microSD after a supervisor trip | assume the card lost power and re-init from scratch | `R51` pulls the switch off whenever the MCU is in reset, so a reset *is* a card power cycle |
| microSD filesystem | FatFS, FAT32, cluster-aligned 512-byte block I/O, `f_sync` on a fixed cadence, pre-allocate sample files, `f_rename` on close for finalisation, and a mount-time check/repair pass for orphaned pre-allocated chains | the owner's requirement is reliability over speed; see §11 for what power loss still costs |
| microSD throughput evidence | sustained sequential write ≥ 1 MB/s end-to-end on ≥ 3 brands, plus a write-latency histogram (99.9th percentile and worst case) | raw bus ceiling is 2.60 MB/s at 20.83 MHz; reference stack reports 2.75–2.92 MiB/s — our claim is only made after §12 step 12 |
| LED timing | U1 GPIO16–19, four parallel PIO state machines | period ≥ 1.2 µs; **a `1` bit must be high ≥ 0.9 µs** (this LED's spec is stricter than the usual 800 ns WS2812 figure — use ~0.95 µs high, 0.30 µs low), `0` bit 0.30 µs high / 0.90 µs low, reset low > 200 µs (use 300 µs) |
| ESP32-C6 control | GPIO4 TX → U0RXD, GPIO5 RX ← U0TXD (via 499 Ω), GPIO6 → `ESP_EN`, GPIO7 → `ESP_BOOT`, GPIO8 pulled high by `R55` | datasheet v1.6 Table 3-3: SPI boot needs GPIO9=1 with **any** GPIO8; **Joint Download Boot needs GPIO8=1 AND GPIO9=0**; GPIO8=0/GPIO9=0 is listed *invalid*. `R15` pulls `ESP_BOOT`/GPIO9 high for normal boot; `R55` pulls GPIO8 high so the download combination is reachable and the invalid one impossible. Firmware drives GPIO7 low with `ESP_EN` low, then pulses `ESP_EN` to enter the bootloader |
| Reset supervision | U13 asserts `RESET` below 2.93 V on +3V3, 10 ms | the RUN pin of U1 and (through D4) the CHIP_PU of U2 both drop; while U1 is in reset its GPIOs float, so there is no bus contention |
| Temperature | U1 GPIO29/ADC3 ← U8 through 1 k + 680 p | V = 500 mV + 10 mV/°C, so 0 °C = 500 mV, 40 °C = 900 mV; the 680 p keeps total CLOAD inside TI's 1000 pF limit |

---

## 9. Deliberate opens and spares

| Pin | Why it is open |
|---|---|
| U10 pin 8 (NC) | datasheet NC |
| U1 pins 55–59 (QSPI_SD3/SCLK/SD0/SD2/SD1) | the RP2354A's 2 MB W25Q16JVWI is bonded to these QSPI pads inside the package; leaving the package pins open keeps one flash die on the bus. A second external NOR/PSRAM needs its own GPIO chip select (datasheet §14.3), not the dedicated CSn |
| U15 pin 3 (ALERT) | not used; poll the INA226 instead — tie to GND only if you enable alert mode |
| Last LED of each chain, pin 1 (DO) | end of chain |
| U1 GPIO0/1, 12–15, 24, 25 | 8 spare GPIOs left, all PIO/ADC capable — keep two for a future button pair and the pack NTC if a 3-wire pack is ever used. GPIO20–23 are the microSD bus and GPIO26/27/28 are its detect, power enable and rail sense (§4b), so they are **not** spare any more; if a future feature needs PIO, count these as taken |
| J4 pads 1 and 8 (card DAT1/DAT2) | 1-bit SPI never uses them, and 4-bit SDIO needs the four data lines consecutive with CLK at D0−2, which is incompatible with the SPI0 hardware set on GPIO20–23 — so 4-bit is a board revision, not a firmware option (§4b) |
| U16 pad 4 (NC) | datasheet NC; the symbol types it no_connect, so ERC stays clean |
| D6 pin 2 (NC) | SOT-23 pin 2 is the package's unused electrode; only pins 1/3 (gate clamp) are wired |
| U2 GPIO0/1 (XTAL_32K), GPIO2/3, 8/12–15, MTMS/MTDI/MTCK/MTDO, SDIO group | 40 MHz main crystal is the only one required; the 32.768 kHz RTC crystal is optional and omitted (internal 136 kHz RC). JTAG/SDIO left as pads if you want them later |
| U2 GPIO12/13 (USB) | the USB-C port belongs to the RP2354A; the ESP32-C6 is flashed over UART1 by the RP2354A. If you want a second, independent USB, that needs a switch or a second connector — not populated |
| Unused ESP32-C6 inputs (GPIO0-3, 12-15, JTAG, SDIO group; GPIO8 now has R55) | left floating in hardware, which is what Espressif's own reference boards do. **Firmware must set every unused pin to an input with a weak pull** (ESP-IDF does this in `esp_intr`/`gpio_init` if asked), otherwise a floating CMOS input can cost standby current. If you would rather solve it in hardware, fit 100 k pull-downs on GPIO8 and GPIO15 (both are strap pins whose default is "floating") |
| `R17` 0 Ω in the RF path | tuning reserve: may become 0 Ω, open, or a small L after measurement |

---

## 9b. What changed in this revision

**Added in this revision — microSD subsystem (§4b):**

| Ref | Part | Why |
|---|---|---|
| J4 | Hirose DM3AT-SF-PEJM5 | user data storage; internal 2 MB NOR is program space, not a sample library |
| U16 | TPS22919DCKR | switched `SD_3V3` with controlled rise (2.7 mV/µs typ) and quick output discharge, so the card can be power-cycled for recovery and never hot-slams the 3.3 V rail |
| D5 | PESD3V3L4UF,115 | 4-line ESD array on the card signal lines; a pocket-carried card is a direct-discharge source |
| R47, R48, R49 | 10 k | bus idle-high pull-ups on CS/DAT3, CMD, DAT0 — Espressif's stated value for SPI mode, inside carlk3's 5–50 k window |
| R50 | 100 k | detect pull-up, on the **unswitched** +3V3 so insertion is visible while the card is off |
| R51 | 4.7 k | ON pulldown: rail off through reset, bootloader and shutdown |
| R52 | 0 Ω | QOD tied to VOUT per SLVSEN5B §8.3.3 |
| C70, C71, C72 | 1 u, 10 u, 100 n | switch input bypass, card reservoir during writes, high-frequency bypass at the socket — together they set the discharge time quoted in §4b |
| R53 | 4.7 k | SCK idle-low from a part rather than from a reset state; 4.7 k is inside the 8.2 k that RP2350-E9 says is needed to beat pad leakage in the undefined logic region |
| R54 + C73 | 1 k + 10 n | brings `SD_3V3` to GPIO28/ADC2 as `SD_SENSE`, so the §6.4.1.3 power-cycle window is measured instead of assumed |

**Review rounds (two external models + one more after verification) — no parts changed, contracts added:**

* Power-down ordering became a hard contract: bus pins go high-Z *after* the rail is commanded off,
  because CS left driving high feeds an unpowered card through its clamp diode (§8, §4b) — the
  original sequence had exactly this bug and a reviewer caught it.
* Off-hold raised from the §6.4.1.3 **floor** of 1 ms to a 10 ms practice target, because the
  measured crossing makes the extra 9 ms free and some cards are crankier than the spec.
* §8 gained the firmware rows that were missing: ACMD41 **HCS** + **CMD58/CCS** + the 2 TB
  addressing ceiling with clean rejection above it, **CMD25** streaming as the precondition of the
  ≈ 2 MB/s prediction (single-block CMD24 with per-sector busy waits lands under 1 MB/s on cheap
  cards), **CMD59** data CRC as the reliability knob, `IE = 0` on GPIO28 while sampling, and the
  `clk_peri` rule that divisor edits happen only with `SSE = 0`, between transactions.

**Round 5 — electrical corrections (schematic changed):**

* **Deleted C13.** A 4.7 µF sat from `/Control/LX_SW` to GND, but `VREG_LX` (U1 pin 48) is the
  core regulator's switching node — the RP2350 pin table says it is *"connected to external
  inductor"* and Figure 22 shows no capacitor there; a bulk cap would hold LX near ground and
  stop the regulator switching. VREG_VIN's 4.7 µF is C11, which was already correct, so C13 was
  surplus and removed. `LX_SW` is now L1 pin 1 → U1 pin 48 only.
* **Flipped and re-specified D4.** The diode-OR was installed backwards (cathode on `ESP_EN`,
  anode on `RESET`), so a supervisor `RESET` pull-down could not reach `CHIP_PU` and GPIO6 on
  `ESP_EN` could sink the reset line instead. Now cathode→`/RESET`, anode→`/Control/ESP_EN`,
  which is what §6 and the reset-supervision row always described. The part was also a BAT54A
  (a dual in SOT-23) on a 2-pad SOD-523; it is now a single Schottky — first set to 1PS76SB40,115, which the round-4 check (Nexperia/DigiKey/Mouser listings) proved is **SOD-323**, not SOD-523; the correct SOD-523 sibling is **1PS79SB40,115**, now in the schematic and datasheet URL.
* **Added D6, a BZX84-C6V8 gate clamp across Q1.** Package pins are a verified fact, not a
  guess: TI SLVSI95B Table 4-1 and onsemi's BZX84 datasheet independently state *SOT-23:
  pin 1 = Anode, pin 2 = No Connection, pin 3 = Cathode* — so D6 uses the library's 3-pin
  `Diode:BZX84Cxx` symbol (its pin numbers equal the physical pad numbers, which a generic
  2-pin zener symbol would mis-map onto pads 1+2), drawn rotated so anode faces the GATE stub
  and cathode the BAT_P stub. The AO3401A `VGS` absolute maximum is **±12 V** (AOS datasheet, "Gate-Source Voltage ±12 V" — an earlier draft of this document claimed ±20 V; the round-4 review caught it)
  and R26 (a resistor) defines the gate but cannot clamp it; a hot-plug or ESD transient on the
  battery lead can drive `VGS` past that and puncture the oxide permanently. D6 breaks down at
  6.1–7.5 V (cathode to `BAT_P`/source, anode to `GATE`), so a negative-`VGS` spike is clipped
  around −6.8 V — worst-case 7.5 V still leaves a third of the ±12 V limit spare — and a positive
  one at +0.7 V, while the normal −4.2 V point stays far above the 6.1 V minimum knee and draws no extra current. This is the reverse-polarity FET's one unprotected node.
* **Corrected three passive MPNs the review caught:** C73 was a `CL05A104` (100 nF) on a 10 n
  value → now `CL05A103`; C6 and C71 carried `CL05A106` (a 0402 code) on 0603 footprints → now
  `CL10A106`. Values and footprints unchanged, only the manufacturer codes now agree with them.
* The board **F8 update is done**: C13 removed, D6 on the board, and every pad re-netted from
  the netlist (pad-by-pad check, 0 missing). The schematic and every netlist-derived table here
  match the board: ERC 0 violations, DRC 0 violations, netlist 758 / 421 / 41.

* Erratum RP2350-E9 is noted as fixed in the A3 stepping (datasheet Appendix C.2.1); `R53` stays
  regardless since stock silicon revision is not the design's problem to track.
* Bring-up grew steps 17 (10 k-cycle rail soak hot/cold + 500 insert/remove bounce cycles) and 18
  (deliberate back-feed assertion test + the brownout matrix that proves the final `f_sync` lands
  before the supervisor trips).
* Claims the reviewers made and that **did not survive checking**: a section-number swap for the
  0.5 V/1 ms rule (v6.00 has it in §6.4.1.3 *and* §6.4.1.5; the ramp is §6.4.1.4, as cited) and a
  pad-reset correction (the RP2350 datasheet §9.3 states input buffer disabled and pulled low at
  reset, explicitly unlike RP2040, which is what the reviewers described). Recorded so the next
  reviewer does not resell them.

**Deleted (they cannot work in this architecture):**

| Ref | Part | Why |
|---|---|---|
| U7 | AMS1117-3.3 LDO | 1.1 V dropout from a 3.0-4.2 V cell means it stops regulating below ≈ 3.6 V and burns a watt at 400 mA; replaced by the U12 buck-boost on the Power sheet |
| U9 | W25Q32JVSS 32 Mbit QSPI NOR | the RP2354A already has a 2 MB W25Q16JVWI stacked on the same QSPI pads; wiring U9's /CS to the dedicated CSn selects both flash dies and puts two drivers on SD0–SD3 |
| C55 | 100 n bypass on U9 | removed with U9 |
| NT1 | 2-pad net tie | no function left in the design; it was not carrying any net |
| R7, R8 | 27 Ω | were 22-33 Ω USB series resistors for the ESP32-C6's USB, which is not routed to a connector; the RP2354A's USB needs none (Raspberry Pi reference has none) |
| R33 | 100 k RESET pull-up | a second pull-up on a net that already has R10 10 k on Control; one intentional pull-up per reset net |

**Moved between sheets:** J1 (USB-C receptacle), R5, R6 (CC Rd pulldowns) → now on the **Power**
sheet with the inlet, fuse, TVS and ESD array, as you asked. D+/D− leave the Power sheet as the
hierarchical labels `USB_DP` / `USB_DM` (sheet pins on Power and Control) and land on U1 pins 51/52.

**Added because the design was not buildable without them:**

| Ref | Part | Why it was mandatory |
|---|---|---|
| X2 + C66/C67 + L5 | 40 MHz crystal, 2 × 12 p, 24 nH | "the chip cannot operate without the external crystal clock" (ESP32-C6 datasheet §4.1.3.3) |
| C68/L6/C69/R17/ANT1 | CLCCL matching + PCB antenna | Espressif RF requirements; without it the C6 cannot transmit at all |
| FB1 + C58-C65 | bead and per-pin capacitance for VDDA3P3/VDDA1/VDDA2/VDDPST1/2 | Espressif power-supply checklist (354 mA TX bursts) |
| R14/C57/D4/R15/R16 | CHIP_PU RC, strap pull-up, supervisor diode, 499 Ω on U0TXD | power-up/reset timing and boot-mode control for the C6 |
| SW2/SW3 + R13 | reset and BOOTSEL buttons, QSPI SS pull-up | needed to program the board over USB with a blank flash |
| J3 | 1 × 4 SWD header | debug/programming without a JTAG pod |
| R12/C5 (680 p) | ADC filter for the TMP235 | TI requires a filter capacitor at the ADC pin; the old 100 n exceeded CLOAD |
| C9, C10, C16-C19, C48-C51 (100 n) | one per RP2354A 3.3 V pin: six IOVDD, ADC_AVDD, USB_OTP_VDD, QSPI_IOVDD (10 capacitors for 9 pins) | RP2350 §6.1.1/§6.1.4/§6.1.5 |
| C6 (10 µF), C7 (22 µF tantalum) | 3.3 V rail bulk | TPS63802 output + ESP32-C6 burst headroom |
| C11 (4.7 µF on +3V3) | the VREG_VIN capacitor | RP2350 §6.1.6 requires 4.7 µF at VREG_VIN |
| C52 (100 n), C8 (4.7 µF) on `DVDD`; C11 (4.7 µF) on `VREG_VIN`; C53 (4.7 µF) on `VREG_AVDD`; C12 (100 n) on `DVDD` | core rail decoupling and the regulator's own supplies. **`VREG_LX` (U1 pin 48) carries the inductor only — no capacitor** | RP2350 pin table: *VREG_LX — switched-mode output, connected to external inductor*; §6.1.6 VREG_VIN 4.7 µF; §6.1.3 + Figure 22 (2 × 100 n near the regulator, 4.7 µF on the far DVDD pin, 4.7 µF after the 33 Ω) |
| C56 (100 n) on U8; C64, C65 (100 n) on VDDPST1/2; C54 (100 n) on RESET; C57 (1 µF) on ESP_EN | per-pin bypassing for the new parts | TI TMP235/Espressif guidance |
| C58-C63 on `3V3A` (2 × 10 µF + 4 × 100 n) | RF-burst reservoirs for VDDA3P3 / VDDA1 / VDDA2 | Espressif: 10 µF per VDDA3P3 pin, bead ≥ 500 mA |
| 300 × 100 n + 4 × 47 µF | LED decoupling and bulk | LED datasheet: "the decoupling capacitance between each lamp bead is essential" |
| D3 | USBLC6-2SC6 | a user-accessible USB-C port needs ESD protection on D+/D−/VBUS (IEC 61000-4-2 L4) |
| R46/C47 | BOOST_EN pull-up + delay | makes the 5 V rail software-controllable, worth ~0.15 A of dark-matrix drain |

**Fixed in the vendor symbol libraries** (shared files under `U-till-NOTDISTRIBUTE/Components`):
the Xinglight LED symbol declared its ground pin as a *power output* and the Espressif symbol left
ANT/CHIP_PU/XTAL as *unspecified*. Both library files and the copies cached inside the sheets were
corrected; that alone removed 301 ERC errors.


---

## 10. Verification record

Datasheets used for every value in this file:

| Part | Source | What it fixed |
|---|---|---|
| BQ25619 | TI SLUSDF8F (rev F, 2025) | I²C `0x6A`, WQFN-24 RTW pinout, `ICHG` 20 mA step/1.5 A max, `IINDPM` 100 mA step, `PSEL` truth table (500 mA high / 2.4 A low), TS unused = 10 k/10 k, VAC tied to VBUS, BTST 47 n, REGN 4.7 µF, PMID ≥10 µF, ship mode REG07[5], QON 0.9–1.3 s, 7 µA ship current, 4.5–5.5 V PMID boost (unused) |
| TLV61070A | TI | 0.5 V reference → 816 k/90.9 k = 4.99 V, 2.2–4.7 µH, EN abs max 7 V, 2.5 A valley limit (not a 5 V current rating), true disconnection when disabled |
| TPS63802 | TI | 0.5 V FB → 511 k/91 k = 3.30 V, 0.47 µH, MODE low = PFM, EN abs max 6 V, PG needs a pull-up < 5.5 V, DLA land pattern (10 pads, 0.6 × 0.25 mm, 0.5 mm pitch, no exposed pad) |
| TPS3838 | TI | K33 = 2.93 V, open-drain RESET, **CT to GND = fixed 10 ms**, MR to VDD if unused |
| MAX17048 | Analog/Maxim | `0x36`, no sense resistor, VDD bypass 0.1 µF, CELL direct to pack+, QSTRT to GND when unused, VCELL 1.2 mV/LSB |
| INA226 | TI | VS 2.7–5.5 V (so +3V3 is legal), common mode 0–36 V, `CAL = 0.00512/(R·I_LSB)` → 512 at 10 mΩ/1 mA |
| RP2350 | Raspberry Pi | QFN-60 pinout, DVDD/IOVDD/VREG decoupling, SMPS 3.3 µH + 4.7 µF + 33 Ω filter, RUN internal 50 k pull-up, BOOTSEL by holding QSPI CSn low at reset, 12 MHz crystal for USB; RP2354A stacks a 2 MB W25Q16JVWI on the QSPI pads, and an external QSPI device needs its own GPIO chip select with IOVDD at 3.3 V (§14.3) |
| RP2350 errata, appendix D.5.1 | Raspberry Pi | **RP2350-E9**: *"the pad pull-down (if enabled) is significantly weaker than the leakage current in this state and therefore isn't strong enough to pull the pad voltage low"*; driving or pulling the pad through ≤ 8.2 kΩ overcomes it — the reason `R53` exists instead of trusting §9.3 alone |
| RP2350 absolute maximum, Table 1680 | Raspberry Pi | voltage at a standard IO may sit between −0.5 V and IOVDD + 0.5 V, and `ADC_AVDD` is nominally 3.3 V full-scale — so `SD_SENSE` on a 3.3 V rail needs no divider; the datasheet gives no ADC source-impedance limit, which is why §12 step 10 compares it to a meter |
| carlk3 example configs | GitHub | `exp_mod_A_SPI.hw_config.c` sets `.baud_rate = 125 MHz / 4` = **31.25 MHz** with `spi_mode = 3`, so that project's published SPI throughput was taken **above** the SD spec's 25 MHz maximum and cannot be transferred to our 20.83 MHz; its write-latency figures (≈ 20 ms average, 31 ms worst) describe card busy time and do transfer |
| Pico 2 schematic | Raspberry Pi RP-008299 | the exact minimum-system reference: ABM8-272-T3 + 2 × 15 p, 1 k on XOUT, W25Q32RV, BOOTSEL button, 5.6 k Rd |
| ESP32-C6 + HW design guidelines | Espressif | 40 MHz crystal compulsory and ±10 ppm, 24 nH series on XTAL_P, CLCCL 0201 matching, bead ≥500 mA on VDDA3P3 with 10 µF per pin, CHIP_PU 10 k + 1 µF, GPIO9 pull-up with no capacitor, 499 Ω on U0TXD, all power pins 3.0–3.6 V with 3.6 V absolute ceiling, TX peak 354 mA |
| XL-1010RGBC-WS2812B | Xinglight | 3.5–5.5 V (100 % spec 4.5–5.5 V), 5 mA per channel, 0.35 mA static, VIH 2.8 V, `T1H ≥ 0.9 µs`, reset > 200 µs, per-LED decoupling mandatory, series protection resistor 20–2 kΩ typical 500 Ω |
| 74AHCT1G125 | TI | VCC 4.5–5.5 V, VIH 2.0 V max → correct 3.3 V → 5 V shifter, ±8 mA drive, pin 1 = /OE |
| TMP235 | TI | 10 mV/°C, 500 mV at 0 °C, CFILTER 680 pF recommended, CLOAD ≤ 1000 pF |
| SD Memory Card Physical Layer Simplified Spec v6.00 | SD Association | Table 3-1 pad assignment + notes 2/3 (DAT1-3 input while unused, 50 k CD/DAT3 pull-up), Table 3-6 note *7 (0.36 W / 100 mA in SPI mode), §4.1 capacity notes (HC cards use block addressing, fixed 512-byte blocks regardless of CMD16), §4.2.3.1 (ACMD41 HCS bit: *"HCS… set to 0 indicates that the host supports neither SDHC nor SDXC Card"*), §4.4 Clock Control (100–400 kHz ACMD41 polling, the < 50 ms re-poll rule, and the 512-byte clock-stop text that shows per-block busy dominates writes), §5.3.2 TRAN_SPEED (25 MHz = Default Speed's mandatory maximum), §6.4.1.1 (1 ms to first command, 74 clocks, CS high), §6.4.1.3/6.4.1.4/6.4.1.5 (0.5 V for 1 ms, ramp 0.1-35 ms monotonic, drive DAT/CMD/CLK low on power-down), §7.2 (CMD0 with valid 0x95 CRC is what selects SPI mode; CMD8 CRC always verified; CRC is off by default after that), §7.2.15 (in SPI mode the host must treat the card as Class 0 — no speed-class guarantee) |
| TPS22919 | TI SLVSEN5B | 1.6-5.5 V, 1.5 A, 90 mΩ at 3.6 V, 2.7 mV/µs typ slew and 1.75 ms turn-on at 3.6 V, fall 0.4 ms typ (CL = 10 µF, QOD shorted), RPD,QOD 24 Ω typ, tFALL = 2.2·RDIS·CL, ON VIH ≥ 1.0 V / VIL ≤ 0.35 V, 530 kΩ smart pull-down, ISC 3 A typ, IQ 8 µA typ, shutdown 2 nA typ, SC-70-6 |
| PESD3V3L4UF | Nexperia | 3.3 V working, four lines, low capacitance, VCL 12 V, Ipp 3 A (8/20 µs), IEC 61000-4-2 level 4, 20 kV, IRM 75 nA, SOT-886, application list includes SIM/microSD sockets |
| DM3AT-SF-PEJM5 | Hirose | microSD socket, 8 contacts + 2 switch pads (normally open), shield tabs |
| no-OS-FatFS-SD-SDIO-SPI-RPi-Pico | carlk3 (reference stack on this silicon) | SPI 2.92 MiB/s write / 2.75 MiB/s read vs SDIO 10.5/12.3 MiB/s; SDIO needs 6 GPIOs with D1-D3 at D0+1..+3 and CLK at D0-2; hardware CS optional and SPI mode 3 is the documented performance knob; card-detect guidance for hot swap |
| Feather RP2040 Adalogger schematic | Adafruit (open hardware) | production precedent: 47 k pull-ups on CS/CMD/DAT0/CLK, CD switch to a GPIO with no external pull-up, card VDD hard-wired to 3V3, no series R, no ESD array |
| AO3401A, USBLC6-2SC6, SMAJ5.0A, W25Q16JVWI, ABM8-272-T3 | diodes/ST/Littelfuse/Winbond/Abracon | FET polarity and RDS(on), IEC 61000-4-2 L4 ESD, clamp vs 22 V VBUS abs max, 2 MiB QSPI 3 V NOR stacked in the RP2354A, 12 MHz CL 10 pF crystal |

Checks run on the assembled project:

```
kicad-cli sch erc --severity-all u-till.kicad_sch → 0 violations (0 errors, 0 warnings)
kicad-cli sch export netlist u-till.kicad_sch     → 758 components, 421 nets, 41 no-connects
kicad-cli pcb drc  --severity-all u-till.kicad_pcb → 0 violations (499 unconnected = unrouted nets)
```

Cross-checks used to write §4b, all from the primary documents rather than from memory:

| Check | How it was verified here |
|---|---|
| SD pin numbering vs connector | `Connector:Micro_SD_Card_Det2` (which `Micro_SD_Card_Det_Hirose_DM3AT` extends) lists pad 1 DAT2, 2 DAT3/CD, 3 CMD, 4 VDD, 5 CLK, 6 VSS, 7 DAT0, 8 DAT1, 9/10 DET, SH — and SD spec Table 3-1 gives the same card-side assignment. **Still to be proven with a meter on a real socket** (§12 step 12) because the simplified spec has no microSD pad table |
| GPIO mux | RP2350 datasheet Table 677 rows 20–27 read directly: 20 SPI0 RX, 21 SPI0 CSn, 22 SPI0 SCK, 23 SPI0 TX, 24 SPI1 RX, 25 SPI1 CSn, 26 SPI1 SCK, 27 SPI1 TX |
| Pad reset state | §9.3: output high-impedance, input disabled, **pulled low**, isolation latches set — the basis for "off by default" and for SCK idling low without a resistor |
| Hardware CS behaviour | §12.3.4: `SSPFSSOUT` pulses high between back-to-back data words — the reason CS is a SIO GPIO |
| SPI clock arithmetic | §12.3.4.6.1: `F = clk_peri/(CPSDVSR×(1+SCR))`, CPSDVSR even 2–254; Table 573 clk_peri 12–150 MHz |
| SPI TX tristate | §12.3.1: TX output enable is driven by `nSSPOE`, tristated when deselected **in slave mode** only — so a master-mode TX pin can still drive an unpowered card |
| Switch timing | SLVSEN5B cites these by section, not by numbered table, so that is how they are cited here. **§6.5 Electrical Characteristics**: VIN 1.6–5.5 V, IMAX 1.5 A, Ron 90 mΩ typ / 150 mΩ max (3.6 V, IOUT 200 mA; 250 mΩ max over −40…125 °C), IQ 8 µA typ, ISD 2 nA typ, ON leakage 100 nA max, `RPD,ON` 530 kΩ typ, `RPD,QOD` 24 Ω typ, and **two** short-circuit limits — ISC 3 A typ while VOUT ≤ VIN − 1.5 V, but only 30–900 mA typ 500 mA once VOUT has fallen below VSC (≈ VIN − VOUT = 0.36 V typ), which is the regime a genuinely shorted card sits in. **§6.6 Switching Characteristics**, measured with CL = 0.1 µF and RL = 100 Ω: tON 1750 µs, tR 1100 µs, SRON 2.7 mV/µs at VIN 3.6 V, tOFF 6 µs, tFALL 10 µs at CL = 0.1 µF / **0.4 ms at CL = 10 µF with RQOD shorted** / 3.5 ms with RL open and RQOD = 100 Ω / 4 ms at CL = 100 µF; its note (1) reads *"Output may not discharge completely if QOD is not connected to VOUT"*. **§8.3.3**: `RDIS = RPD,QOD + RQOD`, `tFALL = 2.2 × (RDIS ∥ RL) × CL` (90→10 %, µs from Ω and µF), with the three QOD configurations listed there and in **Table 2 (§8.4)**. **§8.3.3.1**: fall times get *longer* when VIN itself is being removed. **§6.3**: VIH ≥ 1.0 V, VIL ≤ 0.35 V. **§5**: *"Do not leave ON floating"* |
| Card power ceiling | SD spec **§4.2.3.1** and the note *7 to Table 3-6 (§3.9.6): in SPI mode XPC is not supported and power shall be up to 0.36 W (100 mA at 3.6 V on VDD1); note *6 warns the actual maximum is bounded by the mechanical/thermal addenda instead. It is a host supply capability requirement, not a measurement of what a card draws |
| Power-cycle window | SD spec §6.4.1.1 (ready 1 ms after VDD_min, 74 clocks), §6.4.1.3 (below 0.5 V for ≥ 1 ms), §6.4.1.4 (ramp 0.1–35 ms, monotonic), §6.4.1.5 (drive DAT/CMD/CLK to 0 during power down) |
| Pull-up practice | Adafruit Feather RP2040 Adalogger schematic read as text: `MICROSD_MOLEX_0473521001`, CD switch → GPIO16, 47 k pull-ups on CLK/CMD/DAT0/DAT3, card VDD straight to +3V3, no ESD part, no series resistors |
| Reference-stack numbers, read carefully | carlk3's README reports SPI 2.92 MiB/s write / 2.75 MiB/s read and SDIO 10.5/12.3 MiB/s — but its own `exp_mod_A_SPI.hw_config.c` sets `.baud_rate = 125 MHz / 4` = 31.25 MHz with `spi_mode = 3`, and the README says SPI at 31.5 MHz is "pretty demanding electrically". Those figures are therefore **above** the SD spec's 25 MHz maximum and are not a claim about our bus; §4b uses them only for the latency shape (~20 ms average, 31 ms worst SPI write chunk), which is clock-independent card behaviour |
| Card current, exactly | SD spec **§4.2.3.1 (ACMD41)**: with XPC = 0 the card operates at up to 0.36 W (100 mA at 3.6 V on VDD1) in Default Speed or SDR12, and with XPC = 1 up to 0.54 W (150 mA) — the note to **Table 3-6 (§3.9.6)** adds that in SPI mode XPC is not supported so power shall be up to 0.36 W. Separately, **Table 5-10 / Table 5-11 (§5.3.2)** let a card *declare* `VDD_R/W_CURR_MAX` code 7 = **200 mA**, with *"Maximum current consumption is average over 1second"* and *"The host should check the maximum current consumption by mode 0 operation"*. Two different things: the 0.36 W line bounds what the **host must be able to supply**, the CSD bounds what a card promises to **average**. Neither is a transient ceiling, which is why §2b calls the 110 mA a reserve and §12 makes the peak a measurement, and why firmware should read the CSD and re-check the budget per card |
| Power-cycle window | SD spec **§6.4.1.1** (card must accept the first command within 1 ms of VDD_min; may use up to 74 clocks), **§6.4.1.2** (host keeps VDD < 0.5 V for > 1 ms before ramping; VDD_min within 250 ms; ≥ 74 clocks with CMD high, CS high in SPI mode), **§6.4.1.3** (below 0.5 V, at least 1 ms), **§6.4.1.4** (monotonic ramp, 0.1 ms min, 35 ms max for 2.7–3.6 V, wait for stable, then 1 ms before the 74 clocks), **§6.4.1.5** (on power-down DAT/CMD/CLK disconnected or driven to logical 0 *"to avoid a situation that the operating current is drawn through the signal lines"*), **§7.2.1** (SPI mode is entered only if CS is asserted during CMD0; the only way back to SD mode is a power cycle) |

Two findings from an independent adversarial review changed the design:

1. **BLOCKER — current budget.** Sensing the 5 V output could not protect a 2 A cell, because at
   3.0 V a 1.2 A 5 V load is already ≈ 2.4 A out of the pack. The shunt moved to `SYS`→`VSYS`
   and the firmware rule is now expressed in cell current (cap 1.6 A).
2. **BLOCKER — reverse-polarity gap.** `BATSNS` and the fuel gauge were tied to the *connector*
   side of Q1, so a reversed pack would drive a −4 V into pins rated −0.3 V. Q1 is now upstream
   of everything: `BAT_RAW` (connector) → Q1 → `BAT_P` (protected), and the charger's BAT, BATSNS
   and the gauge all hang off `BAT_P`. Cost: about 35 mV of FET drop at the practical charge
   current, which is well inside CV tolerance; benefit: no IC pin ever sees a negative battery.

Also corrected: the vendor XL-1010 symbol declared its ground pin as a *power output* (301 ERC
errors) and the ESP32-C6 symbol left ANT/CHIP_PU/XTAL as *unspecified*; both cached copies and the
two vendor `.kicad_sym` files in `U-till-NOTDISTRIBUTE/Components` were fixed, and duplicate
`#PWR`/`#FLG` references across sheets were renumbered project-wide (they were the cause of the
"annotation errors" warning). The duplicate `RESET` pull-up was removed (R33 deleted; R10 10 k on
Control is the only one).

---

## 11. Known risks, stated plainly

* **Antenna performance is not proven.** The CLCCL values are Espressif's initial numbers; a real
  measurement (or their tuning procedure) is still required, and the corner must be cleared on
  every layer. Budget a spin where these parts may change value.
* **No cell temperature protection.** The pack has no NTC line, so `TS` is a fixed divider.
  If you ever move to a 3-wire pack, populate an NTC from TS to ground and drop R21.
* **Charge speed is limited by the port policy.** `PSEL` high = 500 mA input limit is the safe
  default for an unknown USB source; only raise `IINDPM` in firmware once the source is known.
* **The cell, not the boost, is the ceiling.** From a 3.0 V cell, a 5 V load of 0.8 A already needs
  1.7 A — over the 1.6 A design cap — and 1.0 A needs about 2.0 A, which is the pack's own rating.
  The boost is not the limiter: the TLV61070A valley limit (2.45 A typical, 1.8 A minimum over
  temperature) works out to about 1.1-1.4 A at 5 V from a 3.0 V input, so the converter will happily
  ask the pack for more than the pack can give. Nothing on the board stops that except firmware
  reading the INA226.
* **What F1 actually protects.** The 3 A fuse is on the *USB input* path: it protects the VBUS trace,
  the TVS and the charger from a shorted or mis-wired cable/source. It does nothing for the battery
  side — there is no fuse on the pack, because the pack's own DW01/8205A board and the firmware's
  1.6 A cell-current cap are what guard the cell. If you want a hardware battery-side fuse, that has
  to be a separate element in `BAT_RAW`, and it must not be sized so low that normal 1.6 A peaks blow
  it (a 2.5 A–3 A slow-blow with a verified trip curve would be the starting point, not a decision
  I can make for your fault case).
* **Buffer back-feed has one scenario firmware cannot cover.** The rule "data low before `BOOST_EN`
  low" covers deliberate shutdown. It does not cover the 5 V rail *sagging* under a load step: if
  +5 V falls below about 3.8 V while the buffers are still being driven at 3.3 V, their input ESD
  diodes conduct into the 5 V rail. The guard is the current cap itself — never command more than the
  boost can supply, so the rail never sags. If bench testing shows sag anyway, fit 1 kΩ series
  resistors between the RP2354A and each buffer input (that limits the back-feed path to about 1 mA)
  and treat it as a revision-2 change.
* **Transient headroom is calculated, not measured.** 3V3 during a 354 mA Wi-Fi burst and +5V during
  a 1 A LED step are budgets, not proofs: effective ceramic capacitance at DC bias is well below the
  nominal value, and the loop cannot be verified without a scope on the assembled board. §12 tells
  you where to probe.
* **Program storage is the 2 MB in-package flash; user data is the microSD.** The RP2354A's
  W25Q16JVWI holds the boot image and whatever littlefs state fits beside it; the QSPI package
  pins are not a socket for a second NOR. Anything bigger belongs on `J4`, whose contract —
  pin map, clock, power sequencing, what is still unmeasured — is §4b.
* **Q1 blocks a reversed pack only while the cell is the only source.** With VBUS absent, a reversed
  pack leaves VGS ≈ 0 and the body diode reverse-biased — blocked. But plugged into a charger,
  U10 regulates `BAT_P` (Q1's source) to ≈ 4.2 V while its gate sits at 0 V, so VGS = −4.2 V and
  Q1 turns **on**, feeding charger current straight into a reversed cell. The one-PMOS textbook
  circuit cannot cover the charger-connected case — Analog Devices' battery-reverse application
  note says so explicitly. The saving dependency is the pack's own protection PCB: a standard
  two-FET protection board presents anti-series body diodes that block reverse-applied charge.
  **Open until proven: SR674361P/Mikroe-1120 must be confirmed to carry a protection PCB (§12
  step 19); if it does not, this needs back-to-back FETs or a keyed connector — a board decision,
  not a firmware one.**
* **D6 is a soft clamp, and that is the honest description.** The zener current loop is
  BAT_P → D6 → gate node → R26 100 k → GND, so at µs hot-plug slew the device self-balances
  well below its 6.8 V nominal before appreciable current flows — which is what keeps the
  nA-level standby leakage claim true at 4.2 V across a non-conducting zener. At ns ESD slew the
  junction capacitance couples part of the edge onto the gate; the AO3401A's own ESD class plus
  §12 step 16 decide whether that is acceptable. A hard TVS on the cell rail would clamp better
  and leak worse; the zener on gate-source was chosen for the leakage budget, and the choice is
  recorded here so a bench surprise revisits it with data.
* **A +3V3 collapse makes the card rail discharge slower, not faster.** SLVSEN5B §8.3.3.1: when
  system power is removed the internal `RPD` weakens past a certain VIN and *"this will result in
  longer fall times"*. That is precisely the brownout case in which we need a real power cycle, and
  it is the strongest reason the discharge is measured on `SD_SENSE` instead of timed.
* **The rail sense is an aid, not a guarantee.** `R54` 1 k with `C73` 10 n give τ = 10 µs,
  about 55× quicker than the ≈ 0.55 ms crossing it must resolve. But the RP2350 datasheet gives no
  ADC full-scale and no source-impedance limit — §12.4.3 publishes only 12-bit, 9.2 ENOB and
  500 kS/s on an independent 48 MHz clock — so §12 step 10 ties the code to a scope and a meter
  before firmware is allowed to rely on it. Datasheet hygiene while sampling: keep the pad's
  digital input buffer **disabled** (`IE = 0`) — §9.1 says exactly that for pads *“connected to an
  analogue signal”*, and under E9 an enabled input drifting near mid-rail is the erratum's own
  trigger, which a discharging rail does transiently. If they disagree at the 0.5 V crossing, `R54` changes;
  the threshold in the code does not.
* **The card slot is an aperture in an RF noisier box.** The socket shield goes to GND (`J4` SH,
  §4), but a case opening over a 300-LED matrix driven by 5 V logic edges is a slot antenna
  candidate at exactly the frequency where enclosures fail emissions. The board can only do its
  part: shield tabs stitched to a solid GND pour with no moat under the socket, the LED data
  edges kept away from the slot zone, and the pour kept continuous around the aperture — all in
  §12b. Anything beyond that is the enclosure's problem, and it *is* still an open item.
* **`R53` and `D5` do not shape the clock edges.** A reviewer asked whether a 4.7 k pull-down
  slows the fall at 20.83 MHz: it does not — while the pad drives, only the pad and the total node
  capacitance (socket, trace, `D5`'s unknown pF) set the edge, and the resistor just holds the
  idle level. Whether that node still has clean margins at 20.83 MHz is a scope measurement,
  listed with the `D5` capacitance gap below.
* **microSD: what is proven and what is not.** Proven from primary documents: the pin mux, the
  pad reset state, the SPI clock arithmetic, the switch timings, the spec's power-up/power-down
  windows, Adafruit's production pull-up values. **Not proven, and treated as open:** sustained
  throughput on our layout, real inrush and discharge waveforms, the card brands we will support,
  and whether `D5`'s capacitance matters at 20.83 MHz. None of these can be closed on paper.
* **Connector pad numbering is a meter test, not a datasheet quote.** The simplified SD spec has
  no microSD pad table; the pad↔signal mapping used here comes from the KiCad Hirose symbol and
  must be confirmed against Hirose's 2D drawing and by continuity on a built socket before release.
  A reversed DAT0/DAT1 assumption would show up as a card that never answers CMD17.
* **No hot-swap promise.** `SD_PWR_EN` only rises after the detect switch has been stable, which is
  what makes "the card is never inserted into a live rail" true — but it relies on switch bounce
  being shorter than the debounce window, which is not specified for this socket. If benching shows
  long bounce, widen the window in firmware; the hardware has no RC on the detect line on purpose.
* **FatFS is not power-fail safe.** A cell brownout or a ship-mode cutoff in the middle of a write
  can lose the newest take and can leave directory metadata inconsistent. Pre-allocation, 512-byte
  alignment, `f_sync` cadence and rename-on-finalise shrink the window; they do not close it. The
  cutoff path at 3.00 V must stop writing, sync, then ship (§12 step 9), and the "pull the battery
  during a write" test is a release gate. What the product may *say* to the user, and the most that
  is honest: **a sample shown as saved is safe; a recording in progress when power is lost may be
  lost; if the card reports an error it is checked and offered for repair on next insert.** FAT32
  cannot promise zero corruption, and claiming it will embarrass the project after the first field
  failure.
* **4-bit SDIO is off the table by pin arithmetic, not by preference.** If a future feature needs
  more than ~2.6 MB/s raw, the answer is a different pin plan on a new revision (§4b).
* **Back-powering is a firmware contract, not a circuit.** With the rail off, a host pin driven high
  feeds an unpowered card through its clamp diode. The hardware defaults off (`R51`, pad reset
  state, pull-ups on the switched rail), but any firmware that drives SCK/MOSI/CS high before
  enabling or after disabling breaks it silently. §8 states the exact ordering.
* **A supervisor trip is a card power cycle.** `R51` drops `SD_3V3` whenever the MCU is in reset,
  so after any 2.93 V brownout the card must be re-initialised from scratch — the alternative,
  keeping the card alive through reset, is what makes a wedged card unrecoverable.
* **`+3V3` headroom is shared with the radio.** Card writes (110 mA allocation, up to 200 mA if a
  card declares it), ESP32-C6 TX bursts (354 mA) and matrix brightness all land on the same
  buck-boost with 0.37 V of margin above the supervisor threshold. §12 step 11 measures them
  together; until then the budget table is arithmetic, not evidence.
* **The 40 MHz crystal for the ESP32-C6 needs a stock check**: specified as 5032, 2-pin,
  40.000 MHz, +-10 ppm, CL 10 pF, ESR <= 35 ohm; the two 12 pF load capacitors must be retuned to
  whichever crystal is actually bought (C = 2*(CL - Cstray), Cstray ~ 3 p).
* **The PCB is still placement-only.** Nothing in this document has been routed; the schematic is
  now the reliable source of truth and the board must be rebuilt from it.

## 12. Bring-up checklist (do it in this order, with the pack disconnected first)

1. **Power only, no battery, no LEDs.** Supply 5 V to VBUS on a bench PSU current-limited to
   200 mA. Confirm: `REGN` ≈ 5 V at U10 pin 22, `SYS` present, `+3V3` = 3.30 V ±1 %,
   `DVDD` = 1.10 V (U1 only if the RP2354A is fitted; if not, DVDD still exists on `Control/DVDD`).
   Measure quiescent current: expect well under 15 mA with BOOST_EN low.
2. **BOOST_EN behaviour.** Drive GPIO11 low → +5 V must collapse to ≈0 V; release (or rely on
   R46) → +5 V returns to 4.99 V. If the rail stays dead, check R46/C47 and U11 pin 3.
3. **I²C.** With the MCU in reset-free state, poll the bus: expect `0x6A` (U10), `0x36` (U14),
   `0x40` (U15). A missing address almost always means the pull-ups (R39/R40) are on the wrong
   rail or the MCU is holding SDA low while unpowered.
4. **Charger.** Attach the pack, read `VBUS_GD`, then set `ICHG` = code 5 (100 mA) and confirm
   the pack current on the bench PSU is roughly 100–120 mA. Then walk up to 1.5 A and confirm
   `IINDPM` throttling instead of the PSU folding down.
5. **Monitor calibration.** Read the INA226 shunt register with a known 5 V load and compare with
   a meter; `CAL = 512` assumes exactly 10 mΩ — if your shunt is 5 mΩ or 25 mΩ, recompute.
6. **MCU.** There is no external flash to fit: the RP2354A boots from its in-package
   2 MB W25Q16JVWI. Check QSPI SS idles high, then hold BOOTSEL while applying power
   and confirm the UF2 drive.
7. **Radio.** Confirm the 40 MHz crystal oscillates (measure the U0TXD/UART log baud rate or probe
   XTAL amplitude, Espressif wants > 500 mV). Then check RSSI at a fixed distance; if TX current
   spikes or EVM is poor, the 3V3A bead/cap network or the CLCCL values are the suspects.
   Do not run the PA with the antenna disconnected.
8. **Matrix, last.** Power the 5 V rail with the data pins held low, verify every LED's 100 n is
   on the same pads as its LED, then send a single-pixel pattern and walk it down all four chains.
   If the tail of one band misbehaves only at high brightness, the 5 V mesh (not the data) is the
   problem — measure droop at the far corner of that band with a scope, not with the INA226's
   averaged reading.
9. **Cutoff test.** Discharge the pack to 3.05 V, force maximum legal brightness and confirm the
   firmware saves state and ships the charger before the supervisor asserts; verify the pack's own
   protection has not been reached (it should never trip in normal use).
10. **microSD, hardware only first.** With the pack connected and the MCU in reset, confirm
    `SD_3V3` is 0 V (that is `R51` and the pad reset state doing their job). Drive GPIO27 high and
    scope `SD_3V3`: it should ramp in roughly 1.75 ms with no ringing and no visible dip on `+3V3`.
    Drive GPIO27 low and record the time from 3.3 V to below 0.5 V — the datasheet arithmetic says
    about 0.5 ms with 10.1 µF, and the measured curve is what firmware's off-window must satisfy.
    Repeat with the worst card in the basket, because a card's own capacitance is published
    nowhere. Then check `SD_SENSE` against the same trace: it must agree within a few tens of
    millivolts at the 0.5 V crossing before firmware is allowed to trust it.
11. **microSD, rail integrity under load.** With a card inserted and writing, run ESP32-C6 TX
    bursts and the matrix at maximum legal brightness at the same time, and record the lowest `+3V3`
    at the MCU and at the supervisor input. It must stay clear of 2.93 V with margin; if it does
    not, the fix is brightness/whisper-sync policy or more `SD_3V3`/3V3 capacitance, not a higher
    supervisor threshold.
12. **microSD, insertion sequence.** With the bus idle and the rail off, insert a card and confirm
    `SD_CD` (GPIO26) changes state and settles within 10-20 ms; confirm no clock appears before
    enable, and that the first thing the card sees is ≥ 74 clocks with CS high. Also verify pad
    numbering with a meter on a bare socket: continuity from J4 pad 2 to the CS net, pad 3 to CMD,
    pad 5 to CLK, pad 7 to DAT0, and that pads 9/10 are the switch and nothing else.
13. **microSD, first mount.** CMD0 goes out in a **retry loop**, not once — some cards need
    several attempts after the 74 clocks, and the reference stack does exactly this. Then expect
    CMD1/ACMD41 to succeed within the 1 s initialisation timeout on every brand in the basket;
    poll ACMD41 generously (slow cards exist) and verify HCS went out and CCS came back. If a card answers 0x01 forever, check `SD_3V3` ripple before
    blaming the card. If reads work and writes crawl, that is normal card behaviour, not a bus
    fault — the write path is what step 14 is for.
14. **microSD, throughput and worst case.** Sustained sequential write ≥ 1 MB/s end-to-end on at
    least three brands and capacities, with `f_write`/`f_sync` timings logged; record the write
    latency histogram and the 99.9th percentile stall, then set the RAM buffer to cover the worst
    stall you can survive. Repeat at 3.0 V cell, at full brightness and during Wi-Fi activity.
    Note that SD spec §7.2.15 makes the card Class 0 in SPI mode — a "Class 10" card earns no
    promise here, so this step is the acceptance test, not the label on the card.
15. **microSD, failure injection.** Three different failures, because they break different things:
    - pull the card during a write — expect new transactions to stop, a clean unmount, no crash, and
      the file truncated rather than corrupt;
    - cut cell power at **randomised** points inside sustained writes, a few hundred trials rather
      than one hand-picked moment, then boot and check what the filesystem reports and whether the
      last valid record can actually be recovered. A single tidy `f_sync` test misses exactly the
      metadata cases that lose data;
    - power-cycle the rail through the measured discharge window and confirm the card
      re-initialises from scratch, which is what SD spec §7.2.1 requires.
16. **microSD, ESD.** Contact-discharge the socket per IEC 61000-4-2 level 4 (the `D5` part is
    specified to it) with the card present and the filesystem mounted, and check for silent
    corruption, not just for surviving silicon. Watch three things a passing bench report hides:
    spurious `TPS3838` resets, `SD_CD` glitches registering phantom insertions, and residual
    overshoot measured **at the RP2350 pads**, not just at the socket — the clamp's ground via and
    its return to the socket shield have to be the short path or the protection is decorative.
17. **microSD, cycle soak.** Ten thousand enable → init → write → discharge → re-enable cycles at
    room temperature, then a smaller sweep hot and cold, probing `SD_3V3` *at the socket* with a
    high-impedance tip. This is where the typ-only `RPD,QOD`, the MLCC derating of `C71` at cold
    and the undocumented card-side load all get priced in. Add 500 rapid insert/remove cycles on
    the detect switch: `SD_PWR_EN` must never rise mid-bounce.
18. **microSD, back-feed invariant test.** Make the §4b contract ("no SD pin drives high while
    `SD_3V3` is off") executable: a debug build asserts if any of GPIO20–23 outputs high while the
    sense reads below 0.5 V, then *deliberately violates it* on the bench for each pin, including
    on the crash/re-entry path where a transaction was half-done. Separately, brownout matrix:
    sweep the cell down through 3.00 V and 2.93 V with {LEDs off, full} × {ESP idle, TX} × {SD
    idle, writing} and prove the final `f_sync` completes **before** the supervisor trips; if the
    margin is thin, shed LEDs before syncing, not after.

19. **Reversed-pack test, with VBUS.** Two cases, because they differ: (a) reversed pack, charger
    off — expect Q1 blocks, measure `BAT_P` (≈ −Δ, no smoke); (b) reversed pack, charger live —
    Q1 is *on* by design of its gate drive, so current will flow into the reversed cell **unless the
    pack's protection PCB blocks it**. Verify the pack's protection board exists and trips (meter +
    teardown of one pack), and measure with the pack deliberately reversed (and a 1 Ω
    sense resistor in series) at 4.2 V. If the pack has no protection PCB, stop: this is the
    back-to-back-FET revision decision (§11 risk), not a bring-up workaround.
20. **Ship-mode current floor.** Enter ship via I²C, then meter the cell lead. The expectation is
    ~30 µA, not the datasheet's 7 µA: `U14` stays alive on `BAT_P` upstream of the charger's
    BATFET. If the measured floor matters against the self-discharge budget, the fix is firmware
    putting U14 to sleep first (its LOW-power mode) or a hardware follow-up — decide with the
    number in hand.

## 12b. Board status — what KiCad has done and what is left

The schematic carries the whole microSD subsystem and so does the board now. Completed in the
board file (design gate: drift 0, **PASS**):

1. **Update PCB from Schematic** imported exactly the 15 footprints with their footprint links:
   `J4` `Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5`, `U16` `SOT-363_SC-70-6`,
   `D5` `SOT-886`, `R47`–`R51`/`R53` `R_0603`, `R52`/`R54` `R_0402`,
   `C70`–`C71` `C_0603`, `C72`–`C73` `C_0402`.
2. The seven changed `U1` pads moved from no-connect to real nets, and pad-level spot checks pass:
   `J4` pads 2/3/4/5/7 carry `SD_CS`/`SD_CMD`/`SD_3V3`/`SD_CLK`/`SD_DAT0` while pads 1/8 sit under
   their no-connect names; `U16` pin 4 is the library NC; `D5` clamps all four signal nets with
   both anode pins on `GND`; `R53` spans `SD_CLK`→`GND`.

Still open, in this order:

Before step 3: the microSD subsystem needs its entry in `DESIGN_NOTES.md`. Bear's rule — no
routing until the component is defined there; placement and netlist hygiene below can proceed
independently of that gate.

3. **Place the SD island** (§4b, §7 rule 11): socket on the chosen board edge, `D5` between
   socket and pull-ups, `R47`–`R49` + `C71`/`C72` tucked at the socket, `R50`–`R54` and `U16`
   beside them; check the card swing path against the pack on the back and the case wall before
   committing position.
4. **Route** the four signals grouped over continuous `In1` ground.
5. **Regenerate artifacts** after placement — the committed renders were made *after* F8 but
   *before* placement, so they honestly show the parts unplaced; they will change again.

3D-model note, settled: every `(model ...)` URI in the board resolves. The five vendor STEP files
are tracked under `components/3dmodels/` (your remote commits), and the rest live in
`/usr/share/kicad/3dmodels` — Fedora spells the directory `3dmodels`, which `render_3d.py` maps
onto `KICAD10_3DMODEL_DIR`, so the mapping is correct as written. The old refuse-to-render
condition is gone: top/bottom/iso all regenerate cleanly, and `no-3d`/unresolvable counts are 0.
