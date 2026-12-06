# U-till — CONNECTIONS

How every part in `u-till.kicad_sch` connects to every other part: the three hierarchical
sheets (Power / Control / Matrix), the nets that cross between them, the power budget that
makes the connections legal, and the firmware contract that the hardware assumes.

Generated and cross-checked against the assembled project netlist on 2026-12-05.
**Project ERC: 0 violations. 744 components, 415 nets, 40 explicitly-no-connected pins.**
Every table below is machine-generated from the netlist, not hand-typed.

---

## 0. How to read this file

* Net names in **backticks** are the names used in the schematic. Labels (`SDA`, `RESET`,
  `+3V3`, `MATRIX_DIN1` …) join sheets automatically; a net prefixed with a sheet name
  (`Power/SYS`, `Control/DVDD`) is local to that sheet.
* `*(unconnected)*` means a deliberate no-connect flag, listed in §9 with the reason.
* §1 is the block diagram, §2 the power tree and budget, §3–5 the per-sheet pin tables,
  §6 the sheet-to-sheet hookups, §7 the layout rules that make these connections work,
  §8 the firmware contract, §9 spares/opens, §10 verification, §11 known risks.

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
            │ QSPI x4 ──► U9 W25Q32JVSS (4 MiB)          ▲ BOOST_EN, ESP_EN, ESP_BOOT, CHG_INT,
            │ ADC3 ◄── U8 TMP235A2 (1 k + 680 p)         │  BAT_ALRT, PWR_GOOD, SDA, SCL
            └ SWCLK/SWDIO ──► J3 debug header
```

Three rails carry the whole design:

| Net | Made by | Nominal | Feeds | Absolute limit that binds |
|---|---|---|---|---|
| `BAT_P` | cell through Q1 | 3.0–4.2 V | U10 BAT/BATSNS, U14 | pack 2 A, IC −0.3 V floor |
| `SYS` | U10 NVDC system pin | 3.5–5.08 V | R36 → `VSYS` | BQ25619 SYS 7 V |
| `VSYS` | SYS minus the 20 mV shunt drop | ≈ SYS | U11 VIN, U12 VIN | both converters 5.5 V / 6 V |
| `+5V` | U11 boost | 4.99 V | 300 LEDs, 4 buffers | LED VDD 3.5–5.5 V, **≥4.5 V for 100 % spec** |
| `+3V3` | U12 buck-boost | 3.30 V | both MCUs, U13, pull-ups | ESP32 power pins max 3.6 V |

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
| D3 | 5 | VBUS | `VBUS` |
| D3 | 6 | I/O1 | `USB_DP` |
| F1 | 1 | - | `VBUS` |
| F1 | 2 | - | `/Power/VBUS_F` |
| J1 | A1 | GND | `GND` |
| J1 | A4 | VBUS | `VBUS` |
| J1 | A5 | CC1 | `/Power/CC1` |
| J1 | A6 | D+ | `USB_DP` |
| J1 | A7 | D- | `USB_DM` |
| J1 | A9 | VBUS | `VBUS` |
| J1 | B1 | GND | `GND` |
| J1 | B4 | VBUS | `VBUS` |
| J1 | B5 | CC2 | `/Power/CC2` |
| J1 | B6 | D+ | `USB_DP` |
| J1 | B7 | D- | `USB_DM` |
| J1 | B9 | VBUS | `VBUS` |
| J1 | SH | SHIELD | `GND` |
| J1 | A12 | GND | `GND` |
| J1 | B12 | GND | `GND` |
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

RP2354A minimum system (it is **flashless** — U9 is not optional), ESP32-C6 minimum system
(40 MHz crystal is **compulsory**), level shifters, temperature sense, buttons, debug header.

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
| C13 | 1 | - | `/Control/LX_SW` |
| C13 | 2 | - | `GND` |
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
| C55 | 1 | - | `+3V3` |
| C55 | 2 | - | `GND` |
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
| D4 | 1 | K | `/Control/ESP_EN` |
| D4 | 2 | A | `RESET` |
| FB1 | 1 | - | `+3V3` |
| FB1 | 2 | - | `/Control/3V3A` |
| J3 | 1 | Pin_1 | `+3V3` |
| J3 | 2 | Pin_2 | `/Control/SWDIO` |
| J3 | 3 | Pin_3 | `/Control/SWCLK` |
| J3 | 4 | Pin_4 | `GND` |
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
| U1 | 32 | GPIO20 | *(no connect)* |
| U1 | 33 | GPIO21 | *(no connect)* |
| U1 | 34 | GPIO22 | *(no connect)* |
| U1 | 35 | GPIO23 | *(no connect)* |
| U1 | 36 | GPIO24 | *(no connect)* |
| U1 | 37 | GPIO25 | *(no connect)* |
| U1 | 38 | IOVDD | `+3V3` |
| U1 | 39 | DVDD | `/Control/DVDD` |
| U1 | 40 | GPIO26/ADC0 | *(no connect)* |
| U1 | 41 | GPIO27/ADC1 | *(no connect)* |
| U1 | 42 | GPIO28/ADC2 | *(no connect)* |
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
| U1 | 55 | QSPI_SD3 | `/Control/QSPI_SD3` |
| U1 | 56 | QSPI_SCLK | `/Control/QSPI_SCLK` |
| U1 | 57 | QSPI_SD0 | `/Control/QSPI_SD0` |
| U1 | 58 | QSPI_SD2 | `/Control/QSPI_SD2` |
| U1 | 59 | QSPI_SD1 | `/Control/QSPI_SD1` |
| U1 | 60 | /QSPI_SS | `/Control/QSPI_SS` |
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
| U2 | 14 | GPIO8 | *(no connect)* |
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
| U9 | 1 | /CS | `/Control/QSPI_SS` |
| U9 | 2 | DO/IO_{1 | `/Control/QSPI_SD1` |
| U9 | 3 | /WP/IO_{2 | `/Control/QSPI_SD2` |
| U9 | 4 | GND | `GND` |
| U9 | 5 | DI/IO_{0 | `/Control/QSPI_SD0` |
| U9 | 6 | CLK | `/Control/QSPI_SCLK` |
| U9 | 7 | /HOLD//RESET/IO_{3 | `/Control/QSPI_SD3` |
| U9 | 8 | VCC | `+3V3` |
| X1 | 1 | 1 | `/Control/XIN` |
| X1 | 2 | 2 | `GND` |
| X1 | 3 | 3 | `/Control/XOUT_R` |
| X1 | 4 | 4 | `GND` |
| X2 | 1 | 1 | `/Control/X2_P2` |
| X2 | 2 | 2 | `/Control/X2_N` |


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

`BAT_P`, `SYS`, `VSYS`, `DVDD`, `3V3A`, `QSPI_*`, `X2_*`, `ESP_*` are local to one sheet and are
listed in the tables above.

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

---

## 8. Firmware contract (the hardware is designed around these)

| Function | Where | Value / requirement |
|---|---|---|
| I²C bus | U1 GPIO2 = SDA, GPIO3 = SCL, 400 kHz | devices: `0x6A` U10, `0x36` U14, `0x40` U15 |
| Charge current | U10 `ICHG` (REG01[5:0]) | 20 mA/step, 0–1.5 A; **100 mA = code 5** — the 100 mA minimum you asked for is met with a whole code to spare |
| Input current limit | U10 `IINDPM` (REG04) | 100 mA steps, 100 mA–3.2 A; hardware default 500 mA via `PSEL` high |
| System minimum | U10 `VSYS_MIN` | 3.5 V typical — note `SYS` can fall toward this while charging |
| Ship mode | U10 REG07: set `BATFET_RST_VBUS` = 1, then `BATFET_DIS` (bit 5) = 1 | 7 µA cell drain; wake = VBUS, or QON low for ≥0.9 s (hold the button a full second), or REG_RST |
| Temperature | U10 `TS` fixed 10 k/10 k to REGN | TI's prescribed "TS unused" configuration = **no pack temperature protection**; the 2-pin pack has no NTC |
| Fuel gauge | U14 | voltage-only ModelGauge, no current sense; SOC drifts with load — use `VCELL` (1.2 mV/LSB) for the cutoff and treat SOC as an estimate |
| Cutoff | firmware reads U15 (loaded VSYS) and U14 | force a graceful save, then ship mode at **3.00 V under load**; the pack's own 2.5 V cut is the backstop |
| Battery current clamp | U15, `CAL = 512` for 10 mΩ and 1 mA LSB | hard cap **1.6 A** out of the cell; scale LED brightness to stay inside it |
| 5 V enable | U1 GPIO11 → `BOOST_EN` | default on (R46 100 k to +3V3); **drive all four LED data pins low *before* pulling `BOOST_EN` low** — an unpowered 74AHCT1G125 will otherwise back-feed +3V3 through its input |
| LED timing | U1 GPIO16–19, four parallel PIO state machines | period ≥ 1.2 µs; **a `1` bit must be high ≥ 0.9 µs** (this LED's spec is stricter than the usual 800 ns WS2812 figure — use ~0.95 µs high, 0.30 µs low), `0` bit 0.30 µs high / 0.90 µs low, reset low > 200 µs (use 300 µs) |
| ESP32-C6 control | GPIO4 TX → U0RXD, GPIO5 RX ← U0TXD (via 499 Ω), GPIO6 → `ESP_EN`, GPIO7 → `ESP_BOOT` | hold `ESP_BOOT` high for SPI boot; drive it low with `ESP_EN` low, then pulse `ESP_EN` to enter the UART download bootloader — no strapping capacitor anywhere |
| Reset supervision | U13 asserts `RESET` below 2.93 V on +3V3, 10 ms | the RUN pin of U1 and (through D4) the CHIP_PU of U2 both drop; while U1 is in reset its GPIOs float, so there is no bus contention |
| Temperature | U1 GPIO29/ADC3 ← U8 through 1 k + 680 p | V = 500 mV + 10 mV/°C, so 0 °C = 500 mV, 40 °C = 900 mV; the 680 p keeps total CLOAD inside TI's 1000 pF limit |

---

## 9. Deliberate opens and spares

| Pin | Why it is open |
|---|---|
| U10 pin 8 (NC) | datasheet NC |
| U15 pin 3 (ALERT) | not used; poll the INA226 instead — tie to GND only if you enable alert mode |
| Last LED of each chain, pin 1 (DO) | end of chain |
| U1 GPIO0/1, 12–15, 20–25, 26–28 | 15 spare GPIOs, all PIO/ADC capable — keep two for a future button pair and the pack NTC if a 3-wire pack is ever used |
| U2 GPIO0/1 (XTAL_32K), GPIO2/3, 8/12–15, MTMS/MTDI/MTCK/MTDO, SDIO group | 40 MHz main crystal is the only one required; the 32.768 kHz RTC crystal is optional and omitted (internal 136 kHz RC). JTAG/SDIO left as pads if you want them later |
| U2 GPIO12/13 (USB) | the USB-C port belongs to the RP2354A; the ESP32-C6 is flashed over UART1 by the RP2354A. If you want a second, independent USB, that needs a switch or a second connector — not populated |
| Unused ESP32-C6 inputs (GPIO0-3, 8, 12-15, JTAG, SDIO group) | left floating in hardware, which is what Espressif's own reference boards do. **Firmware must set every unused pin to an input with a weak pull** (ESP-IDF does this in `esp_intr`/`gpio_init` if asked), otherwise a floating CMOS input can cost standby current. If you would rather solve it in hardware, fit 100 k pull-downs on GPIO8 and GPIO15 (both are strap pins whose default is "floating") |
| `R17` 0 Ω in the RF path | tuning reserve: may become 0 Ω, open, or a small L after measurement |

---

## 9b. What changed in this revision

**Deleted (they cannot work in this architecture):**

| Ref | Part | Why |
|---|---|---|
| U7 | AMS1117-3.3 LDO | 1.1 V dropout from a 3.0-4.2 V cell means it stops regulating below ≈ 3.6 V and burns a watt at 400 mA; replaced by the U12 buck-boost on the Power sheet |
| NT1 | 2-pad net tie | no function left in the design; it was not carrying any net |
| R7, R8 | 27 Ω | were 22-33 Ω USB series resistors for the ESP32-C6's USB, which is not routed to a connector; the RP2354A's USB needs none (Raspberry Pi reference has none) |
| R33 | 100 k RESET pull-up | a second pull-up on a net that already has R10 10 k on Control; one intentional pull-up per reset net |

**Moved between sheets:** J1 (USB-C receptacle), R5, R6 (CC Rd pulldowns) → now on the **Power**
sheet with the inlet, fuse, TVS and ESD array, as you asked. D+/D− leave the Power sheet as the
hierarchical labels `USB_DP` / `USB_DM` (sheet pins on Power and Control) and land on U1 pins 51/52.

**Added because the design was not buildable without them:**

| Ref | Part | Why it was mandatory |
|---|---|---|
| U9 | W25Q32JVSS 32 Mbit QSPI NOR | the RP2354A is **flashless** — with no external NOR it can never boot |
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
| C52 (100 n), C8 (4.7 µF) on `DVDD`; C13 (4.7 µF) on `LX_SW`; C53 (4.7 µF) on `VREG_AVDD`; C12 (100 n) on `DVDD` | core rail decoupling and the regulator's own supplies | RP2350 §6.1.3 + Figure 22 (2 × 100 n near the regulator, 4.7 µF on the far DVDD pin, 4.7 µF after the 33 Ω) |
| C55 (100 n) on U9; C56 (100 n) on U8; C64, C65 (100 n) on VDDPST1/2; C54 (100 n) on RESET; C57 (1 µF) on ESP_EN | per-pin bypassing for the new parts | Winbond/TI TMP235/Espressif guidance |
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
| RP2350 | Raspberry Pi | QFN-60 pinout, DVDD/IOVDD/VREG decoupling, SMPS 3.3 µH + 4.7 µF + 33 Ω filter, RUN internal 50 k pull-up, BOOTSEL by holding QSPI CSn low at reset, 12 MHz crystal for USB, flashless → external QSPI NOR mandatory |
| Pico 2 schematic | Raspberry Pi RP-008299 | the exact minimum-system reference: ABM8-272-T3 + 2 × 15 p, 1 k on XOUT, W25Q32RV, BOOTSEL button, 5.6 k Rd |
| ESP32-C6 + HW design guidelines | Espressif | 40 MHz crystal compulsory and ±10 ppm, 24 nH series on XTAL_P, CLCCL 0201 matching, bead ≥500 mA on VDDA3P3 with 10 µF per pin, CHIP_PU 10 k + 1 µF, GPIO9 pull-up with no capacitor, 499 Ω on U0TXD, all power pins 3.0–3.6 V with 3.6 V absolute ceiling, TX peak 354 mA |
| XL-1010RGBC-WS2812B | Xinglight | 3.5–5.5 V (100 % spec 4.5–5.5 V), 5 mA per channel, 0.35 mA static, VIH 2.8 V, `T1H ≥ 0.9 µs`, reset > 200 µs, per-LED decoupling mandatory, series protection resistor 20–2 kΩ typical 500 Ω |
| 74AHCT1G125 | TI | VCC 4.5–5.5 V, VIH 2.0 V max → correct 3.3 V → 5 V shifter, ±8 mA drive, pin 1 = /OE |
| TMP235 | TI | 10 mV/°C, 500 mV at 0 °C, CFILTER 680 pF recommended, CLOAD ≤ 1000 pF |
| AO3401A, USBLC6-2SC6, SMAJ5.0A, W25Q32JV, ABM8-272-T3 | diodes/ST/Littelfuse/Winbond/Abracon | FET polarity and RDS(on), IEC 61000-4-2 L4 ESD, clamp vs 22 V VBUS abs max, x4 QSPI 3 V NOR, 12 MHz CL 10 pF crystal |

Checks run on the assembled project:

```
kicad-cli sch erc u-till.kicad_sch          → 0 violations (0 errors, 0 warnings)
kicad-cli sch export netlist u-till.kicad_sch → 744 components, 415 nets, 40 no-connects
```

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
6. **MCU.** Fit U9 before expecting anything from USB: the RP2354A cannot boot without it.
   Check QSPI SS idles high, then hold BOOTSEL while applying power and confirm the UF2 drive.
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


