# Reservoir Operation Dispatch Simulator

A Python simulator for the daily operation of a hydroelectric reservoir, configured for the **Foz do Areia hydropower plant (UHE Foz do Areia)**.

The **HDSS** (Hydro Dispatch Simulation System) engine takes an ensemble of synthetic inflow series (around 500 at a time) and simulates, day by day, how the plant would dispatch to meet a target generation schedule. It tracks reservoir storage, spillage, head and energy output, and summarizes the water-security and energy-delivery risk of each series.

## Features

- Daily water-balance simulation, **vectorized with NumPy** across all series simultaneously
- Elevation-Volume curve (4th-degree polynomial, PCV) to compute head
- Dispatch driven by a power target: **global**, **monthly** or **daily** (CSV)
- Turbine capacity, ecological flow, minimum/maximum volume and spillage rules
- Inflow transfer from gauging station to plant site by drainage-area ratio
- Batch processing of multiple input files in parallel (`multiprocessing`)
- Per-series summary indicators for risk analysis
- CSV input/output in Brazilian format (`;` separator, `,` decimal)

## How it works

For every day and every series, the engine:

1. **Computes the head.** Reservoir elevation comes from the stored volume via the PCV polynomial. Gross head is the elevation minus the tailrace elevation. Net head is the gross head minus hydraulic losses (fixed in meters or as a percentage).
2. **Computes the required flow** to meet the day's power target by inverting the power equation: `Q = P / (k · H_net)`.
3. **Applies operating limits.** The discharge is capped by the turbines' maximum swallowing capacity and by the available water (inflow plus storage above the minimum operating volume).
4. **Enforces the ecological flow.** Total outflow is never lower than the minimum release.
5. **Updates the water balance.** Volume above the maximum operating level is spilled, and a deficit is recorded whenever the minimum volume would be violated.
6. **Computes the generation (MW)** from the turbined flow and the net head: `P = k · Q_turb · H_net`.

## Project structure

```
.
├── main.py                  # Entry point (single run or parallel batch)
├── config/
│   ├── config.py            # Plant configuration
│   └── meta_diaria.csv      # Daily power target (MW)
└── src/
    ├── interpretador.py     # Reads the inflow series CSV
    ├── simulador.py         # HDSS engine (water balance and generation)
    ├── pcv.py               # Elevation-Volume polynomial
    ├── resumo.py            # Per-series summary metrics
    └── utilidades.py        # Helpers (targets, transfer coefficient, CSV export)
```

## Requirements

- Python 3.10+
- NumPy
- pandas

```bash
pip install numpy pandas
```

## Usage

Place the input CSV files in a `dados/` folder at the project root, then run:

```bash
# Run every .csv found in ./dados (parallel batch)
python main.py

# Run a single input file
python main.py dados/MJD_1931-1969.csv
```

The file name prefix identifies the methodology (e.g. `MFB_`, `MOF_`, `MJD_`) and defines the output folder.

## Input data

### Inflow series (`dados/*.csv`)

Wide-format CSV (`;` separator, `,` decimal):

| ano_simulado | dia_ano | serie_0001 | serie_0002 | ... |
|---|---|---|---|---|
| 1 | 1 | 812,4 | 790,1 | ... |
| 1 | 2 | 805,7 | 801,3 | ... |

- `ano_simulado` and `dia_ano` are required control columns.
- Every other column is treated as one synthetic inflow series (m³/s).

### Daily power target (`config/meta_diaria.csv`)

| dia_ano | meta_mw |
|---|---|
| 1 | 593,49 |
| 2 | 701,70 |

An optional `ano_simulado` column can be included to set a different target per simulated year.

### Plant configuration (`config/config.py`)

All plant parameters are defined in `CONFIG_USINA`:

| Section | Description |
|---|---|
| `pcv` | Elevation-Volume polynomial coefficients |
| `volume` | Minimum, maximum and initial volume (hm³) |
| `vazoes` | Turbine and ecological flow limits (m³/s) |
| `producao` | Specific productivity, tailrace elevation, losses, turbines |
| `despacho` | Target mode (`global`, `mensal` or `diaria`) and target values |
| `transferencia` | Drainage areas of plant and gauging station (km²) |

## Output

Results are saved to `resultados/<methodology>/<simulation_name>/`:

| File | Content |
|---|---|
| `*_producao.csv` | Daily generation (MW) per series |
| `*_vertimento.csv` | Daily spillage (m³/s) per series |
| `*_volumes.csv` | Daily reservoir volume (hm³) per series |
| `*_resumo.csv` | One row per series with summary indicators |

### Summary indicators

- Average generation and minimum annual average generation
- Target adherence (%), days the target was met, average power shortfall
- Days with spillage and total spilled volume
- Days violating the minimum volume and total volume deficit
- Minimum and average reservoir elevation
- Minimum stored energy (EAR, % of useful volume)
- Days operating at maximum turbine capacity
- Largest daily rises and drops in volume and elevation

## License

See the [LICENSE](LICENSE) file for details.
