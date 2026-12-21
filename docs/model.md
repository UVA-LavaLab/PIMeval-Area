# Area Model

This document defines the quantities computed by `pimarea/pim_area_model.py`, the assumptions behind them, and the main physical effects the model does not capture.

## Terminology

| Term | Definition |
|------|------------|
| Bitline | One single-bit column of a subarray. The number of bitlines is the subarray row width in bits. "Column" is reserved for the multi-bit DRAM column, the access granularity. |
| Subarray | An array of `N_row` rows by `N_bl` bitlines with its local sense amplifiers. A bank holds `S` subarrays. |
| Component | An added PIM hardware component, defined by a `[component:<name>]` section of a PIM config |
| Feature | One instance of a component |
| `N_T` | Transistors per feature |
| SALP `k` | Subarray-level parallelism. In the area equations, `k` is the number of PIM-enabled subarrays per bank whose subarray-level hardware is counted. |
| Tier | Transistor-area class of a component. Tier 1 is logic next to the sense amplifiers. Tier 2 is standard-cell logic at subarray or bank scope. |
| `A_1T1C` | Area of one 1T1C cell, `cell_area_F2 x F^2` |

## Transistor Count

Each component obtains `N_T` from one of three sources.

1. **RTL.** The module is synthesized by Yosys and mapped to the gate set NAND, NOR, XOR, XNOR, MUX, and inverters. `pimarea/yosys_blif_analyzer.py` multiplies each mapped cell by a fixed static-CMOS transistor count, for example 2 for an inverter, 4 for NAND and NOR, 6 for MUX, and 8 for XOR and XNOR. Sequential cells are counted as synthesized, with 8 transistors per latch (12 with reset), 12 per D flip-flop, 18 per flip-flop with enable or with reset, and 24 per flip-flop with enable and reset. Cells without a weight are listed in the analysis log and excluded from the total. The shipped modules map only to weighted cells.
2. **Explicit count.** `num_transistors_per_feature` gives `N_T` directly. It is used for schematic-level counts, such as the DRISA shifter and the Fulcrum walkers.
3. **SRAM.** `sram_bits x eq_tr`, where `eq_tr` is the number of equivalent transistors per bit. The defaults are the bitcell transistors: 6 for a single-port (1RW) 6T cell, and 10 for a two-read, one-write (2R1W) cell, which adds two 2-transistor read ports to the 6T cell. Each is priced at the tier's `tr_ratio`, like a logic transistor. The allowance that `tr_ratio` includes for routing, spacing, and whitespace also covers the array periphery (decoders, sense amplifiers, and write drivers) to first order.

An RTL module is never reinterpreted as SRAM. A register file described in RTL is priced as flip-flops. An SRAM array is declared with `sram_bits` and `sram_ports`.

## Transistor Area

Every transistor of a tier occupies the same area,

```
A_T[tier] = R[tier] x A_1T1C
R[tier]   = tr_ratio[tier] x scale[tier] x (tier_tech / dram_tech)^2
```

In the default model, `tr_ratio` is the effective occupied area assigned to one logic transistor in multiples of the 1T1C cell area. It includes the associated routing overhead, spacing, and layout whitespace rather than only the transistor device footprint. `scale` and the technology factor equal 1 unless the optional calibration sections `[tr_ratio_scale]` and `[tech_node]` are loaded. The value of `tr_ratio` for each tier is taken from the first available source in this list.

1. The command line: `--tr_ratio` for both tiers, or `--tr_ratio_t1` and `--tr_ratio_t2`
2. `[tr_ratio]` in a calibration config
3. The CACTI transistor sizes, for CACTI DRAM specifications only (see [experimental.md](experimental.md))
4. The default, 30 for both tiers

The default tier follows the replication scope. `bitline_specific`, `row_specific`, and `dual_contact_cell` components are tier 1, and `subarray_specific` and `higher_level` components are tier 2. A PIM config may override the tier of any component.

When the experimental route-complexity model is enabled, `tr_ratio` instead represents the base transistor and placement area, while the explicit `route_tr` term adds a netlist-dependent routing cost. See [experimental.md](experimental.md).

## Component Area

The area of one component is

```
A_comp = n x N_T x A_T[tier]
```

where `n` is the number of features per subarray (see [configs.md](configs.md) for the count rules). For a bank-level (`higher_level`) component, `n` is the number of features per bank, so `A_comp` is its complete area per bank. The optional routing term of [experimental.md](experimental.md) replaces `N_T` with `N_T + route_tr`.

A dual-contact-cell component with `dcc_doubles_mem_cell_area = true` adds the cell area of one subarray, `N_row x N_bl x A_1T1C`, and has no transistors.

## Area Overhead

Let `L` be the sum of `A_comp` over the subarray-level components (all types except `higher_level`), and `G` the sum of `A_comp` over the bank-level components, that is, their area per bank. The report and `runs.csv` give the overhead at three scopes.

```
subarray overhead = (L + G) / A_subarray
bank overhead     = (k x L + G) / A_bank
die overhead      = num_banks x (k x L + G) / A_die
```

`A_subarray`, `A_bank`, and `A_die` are the baseline areas of the DRAM specification. For a DRAM config, `A_bank = S x A_subarray` and `A_die = num_banks x A_bank / core_to_die_ratio`, so the die overhead equals the bank overhead times `core_to_die_ratio`.

The subarray overhead is a one-subarray-equivalent cost. For subarray-scope comparison, PIMeval-Area treats a bank-level PIM design as a special SALP-1 design. The complete bank-level hardware is attributed to one active PIM subarray and compared with that subarray's baseline area.

This is an accounting convention for comparing bank-level and subarray-level designs. The hardware remains physically at bank scope. The bank and die calculations count the hardware once per bank and amortize its cost over the complete bank baseline. For a design containing only bank-level hardware, the one-subarray-equivalent overhead is `S` times its physical bank overhead.

The per-bitline results follow the same convention. `tr_per_bl_subarray_level` is the number of subarray-level transistors per bitline. `tr_per_bl_bank_level` is the complete bank-level transistor count divided by the number of bitlines in one subarray. It therefore represents the equivalent transistor cost per bitline of the active PIM subarray.

## Properties of the Formulation

The following hold for DRAM configs without the experimental route-complexity term. They follow from the equations above.

- The overhead does not depend on `tech_nm` or `cell_area_F2`, because the component area and the baseline area are both proportional to `A_1T1C`. These two parameters only set absolute areas in um^2.
- The bank overhead does not depend on the number of banks.
- For a `bitline_specific` component, the subarray overhead is `t x R[tier] x cell_to_subarray_ratio / N_row`, where `t` is the number of transistors per bitline. It does not depend on `N_bl` and decreases as `1 / N_row`.
- At SALP `half` or `full`, the bank overhead of subarray-level components is one half or all of their subarray overhead, independent of `S` (for even `S`). At a fixed integer `k`, it scales with `k / S`.
- The subarray overhead of bank-level components does not depend on `S`, and their bank overhead scales with `1 / S`.
- When both tiers share one `tr_ratio`, every overhead of a design without dual-contact cells is proportional to `tr_ratio`.

## Assumptions

1. **Uniform transistor area within a tier.** Each transistor of a tier costs `R[tier] x A_1T1C`, regardless of its function or sizing. The default `tr_ratio` of 30 for both tiers is an assumed value. The studies in `tests/` vary the common ratio from 20 to 40 and the tier-2 ratio from 30 to 120.
2. **Gate-level transistor counts.** Synthesized modules are counted with the static-CMOS weights above, and sequential elements are counted as the flip-flops and latches that Yosys infers.
3. **Additive PIM hardware.** Each component adds its area to an unmodified DRAM array. The baseline itself is not re-laid out.
4. **Replication.** Subarray-level components are present in `k` subarrays of every bank. Bank-level components are present once per bank, independent of `k`. Every bank of the die carries PIM hardware.
5. **Open-bitline arrays.** Adjacent subarrays share a sense-amplifier stripe and cannot be activated simultaneously. For PIM designs that depend on the shared sense amplifiers, the maximum concurrent SALP can therefore be one half of the number of subarrays per bank. A value of `k` above `S / 2` is accepted with a warning.
6. **Generic DRAM physical model.** The fractions `cell_to_subarray_ratio` and `core_to_die_ratio` are fixed per DRAM config. The shipped configs use 0.80 for both, an assumed value.

## Limitations

The model estimates area from transistor counts and does not perform layout. The main physical effects it does not capture are listed below.

- **Layout and pitch.** The default `tr_ratio` includes an aggregate allowance for routing, spacing, and whitespace, but PIMeval-Area does not perform layout or check pitch matching. Architecture-specific wiring and buses, clock and control distribution, and power delivery are not modeled explicitly. The experimental routing term adds a netlist-dependent routing estimate but still does not perform placement or routing.
- **Device sizing.** All transistors of a tier have the same area. Devices larger than minimum-size logic, such as wordline drivers or sense-amplifier transistors, are not distinguished.
- **Shape-independent area fractions.** In a physical array, the sense-amplifier stripes and sub-wordline drivers take a share of the subarray that depends on the number of rows and bitlines. The model keeps `cell_to_subarray_ratio` constant, so a change of subarray shape (`--rows`, `--bitlines`) changes the overhead only through the formula, not through a re-layout. The bank area is the sum of its subarray areas, and structures shared by a bank, such as the global row decoder and the global data lines, fall in the area outside the core.
- **Modified baseline circuits.** A component that replaces an existing circuit, such as a sense amplifier with added logic, is counted with all of its transistors. The area of the circuit it replaces is not subtracted.
- **Capacity.** Rows reserved for computation are not subtracted from the memory capacity. Overheads are relative to the unmodified array.
- **SRAM density.** An SRAM bit is priced as its bitcell transistors at the logic `tr_ratio`, whose allowance for routing, spacing, and whitespace also covers the array periphery. This is a first-order estimate: it does not model the denser bitcell layout or the larger periphery share of small arrays. At `tr_ratio` 30, a 1RW bit is 1,080 F^2, about 6.5 times the CACTI area per bit of a 1 Mb 1RW macro at 22 nm (165.5 F^2, periphery included).
- **One replication factor.** A single `k` applies to all subarray-level components of a design. The open-bitline concurrency limit does not amortize one PIM subarray's local hardware over its adjacent subarray: each enabled PIM subarray carries the full modeled cost of its local components. Hardware shared by a pair of adjacent subarrays and hardware present in every subarray cannot be given different replication in one run.
- **Dual-contact cells.** The cell area is either doubled for the whole subarray or unchanged. A design with a few dual-contact rows cannot be expressed exactly.
- **Area only.** Timing, energy, thermal effects, and yield or redundancy are outside the model.
