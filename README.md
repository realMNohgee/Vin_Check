# Vin_Check
![CI](https://github.com/realMNohgee/Vin_Check/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg) ![License](https://img.shields.io/badge/license-MIT-blue.svg)

Validate and decode US **Vehicle Identification Numbers (VINs)** — the
17-character fingerprint stamped on every car, truck, and motorcycle sold in
the United States. Pure Python 3 standard library, **zero dependencies**.

🧰 **[Tool on Hermtica Marketplace](https://hermtica.com/marketplace)**

## One tool, many domains

| Domain | How Vin_Check helps |
| --- | --- |
| **Automotive & telematics** | Validate VINs at the edge before they enter a fleet, CRM, or service system |
| **Insurance & underwriting** | Reject mistyped VINs that would silently poison quotes and policy records |
| **Fleet & logistics** | Decode make, model year, plant, and world region across thousands of vehicles |
| **Compliance & audit** | Enforce the 49 CFR 565 check-digit rule as a deterministic CI/ingest gate |
| **Data quality & ETL** | Normalize and verify VIN fields in any pipeline via clean, parseable JSON |
| **Agentic AI tool-use** | Deterministic text/JSON output that plugs straight into LLM tool-calling |

## Why it matters for agentic AI

LLM-driven workflows that touch vehicles — insurance quoting, fleet onboarding,
used-car marketplaces, recall triage — need a VIN check that is **deterministic,
dependency-free, and machine-readable**. Vin_Check encodes the NHTSA check-digit
algorithm and the ISO 3780 WMI tables in plain Python, returns structured JSON
on every subcommand, and uses exit codes as hard gates, so an agent can trust a
`check` that exits 0 and flag anything else for human review. No API key, no
network call, no vendor lock-in.

## Install

No install step required — it's a single stdlib file.

```bash
git clone https://github.com/realMNohgee/Vin_Check.git
cd Vin_Check
python3 Vin_Check.py --help
```

## Quick start

```bash
# Validate a VIN (structure + check digit)
python3 Vin_Check.py check 1M8GDM9AXKP042788

# Decode it into region, country, make, model year, plant, and serial
python3 Vin_Check.py decode 1M8GDM9AXKP042788

# List the 30 valid model-year codes
python3 Vin_Check.py years
```

Every subcommand accepts `--format text|json`, before **or** after the
subcommand:

```bash
python3 Vin_Check.py decode 1M8GDM9AXKP042788 --format json
python3 Vin_Check.py --format json decode 1M8GDM9AXKP042788
```

## Examples

**Check (valid):**

```console
$ python3 Vin_Check.py check JHMCM56557C404453
VALID: JHMCM56557C404453
Check digit (position 9): 5
```

**Check (invalid — wrong check digit):**

```console
$ python3 Vin_Check.py check 1M8GDM9A0KP042788
Error: check digit mismatch: position 9 is '0' but should be 'X'
# exit code 1
```

**Decode (text):**

```console
$ python3 Vin_Check.py decode 1M8GDM9AXKP042788
VIN:          1M8GDM9AXKP042788
WMI:          1M8
Region:       North America
Country:      United States
Manufacturer: Mitsubishi (USA)
Model year:   1989 / 2019 (code K)
Plant code:   P
Serial:       042788
Check digit:  X (valid)
```

**Decode (JSON):**

```console
$ python3 Vin_Check.py decode 1M8GDM9AXKP042788 --format json
{
  "vin": "1M8GDM9AXKP042788",
  "wmi": "1M8",
  "region": "North America",
  "country": "United States",
  "manufacturer": "Mitsubishi (USA)",
  "model_year_code": "K",
  "model_years": [1989, 2019],
  "plant_code": "P",
  "serial": "042788",
  "check_digit_ok": true
}
```

**Years:**

```console
$ python3 Vin_Check.py years
A    1980 / 2010
B    1981 / 2011
C    1982 / 2012
...
Y    2000 / 2030
1    2001 / 2031
...
9    2009 / 2039
```

## How the check digit works

Per 49 CFR 565, each character is transliterated (A=1 … H=8, J=1, K=2 … R=9,
S=2 … Z=9, digits map to themselves) and multiplied by a fixed weight
`8 7 6 5 4 3 2 10 0 9 8 7 6 5 4 3 2`. The position-9 check digit makes the
weighted sum divisible by 11; a remainder of 10 is written as `X`. Vin_Check
recomputes that digit and compares it to position 9.

## License

MIT — see [LICENSE](LICENSE).

🧰 **[Tool on Hermtica Marketplace](https://hermtica.com/marketplace)**
