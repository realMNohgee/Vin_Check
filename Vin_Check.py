from __future__ import annotations

# ---------------------------------------------------------------------------
# Vin_Check — validate and decode US Vehicle Identification Numbers (VINs).
# Pure Python 3 standard library. Zero third-party dependencies.
# ---------------------------------------------------------------------------

import argparse
import json
import sys

# Explicit description constant. The `from __future__ import annotations` must
# sit on line 1 (macOS Python 3.9 compatibility), which means a module docstring
# cannot be the first statement — so we use _DESCRIPTION instead of __doc__.
_DESCRIPTION = """\
Vin_Check — validate and decode US Vehicle Identification Numbers (VINs).

A VIN is the 17-character fingerprint stamped on every car, truck, and
motorcycle sold in the United States. Vin_Check validates a VIN's structure
(length, allowed characters, and the position-9 check digit mandated by
49 CFR 565) and decodes it into its World Manufacturer Identifier (WMI),
world region, country, manufacturer, model year, plant code, and serial.

Subcommands:
  check   Validate a 17-character VIN (structure + 49 CFR 565 check digit).
  decode  Decode WMI region/country, manufacturer, model year, plant, serial.
  years   List the 30 valid model-year codes and the years they represent.

Every subcommand accepts --format text|json (before OR after the subcommand).

Domains: automotive · insurance · fleet/logistics · compliance · data quality.
"""

# ---------------------------------------------------------------------------
# Check-digit tables (49 CFR 565 / NHTSA standard)
# ---------------------------------------------------------------------------

# Letter -> numeric value used in the check-digit sum. Letters I, O, Q are
# never used in VINs, so they are intentionally absent from this table.
_TRANSLITERATION = {
    'A': 1, 'B': 2, 'C': 3, 'D': 4, 'E': 5, 'F': 6, 'G': 7, 'H': 8,
    'J': 1, 'K': 2, 'L': 3, 'M': 4, 'N': 5, 'P': 7, 'R': 9,
    'S': 2, 'T': 3, 'U': 4, 'V': 5, 'W': 6, 'X': 7, 'Y': 8, 'Z': 9,
}

# Position weights for the check-digit sum. Position 9 (index 8) is the check
# digit itself and carries weight 0.
_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def _transliterate(ch):
    """Map one VIN character to its numeric value for check-digit math."""
    if ch.isdigit():
        return int(ch)              # digits map to themselves
    return _TRANSLITERATION[ch]     # letters via the NHTSA table


def _expected_check_digit(vin):
    """Compute the check digit a structurally-valid VIN SHOULD carry."""
    total = 0
    for i, ch in enumerate(vin):
        # Position 9 (i == 8) has weight 0, so its value never affects the sum.
        total += _transliterate(ch) * _WEIGHTS[i]
    rem = total % 11
    return 'X' if rem == 10 else str(rem)  # remainder 10 is written as 'X'


# ---------------------------------------------------------------------------
# WMI lookup tables (first 1-3 characters of the VIN)
# ---------------------------------------------------------------------------

# First character -> world region (ISO 3780 assignment).
_REGIONS = {
    'A': 'Africa', 'B': 'Africa', 'C': 'Africa', 'D': 'Africa', 'E': 'Africa',
    'F': 'Africa', 'G': 'Africa', 'H': 'Africa',
    'J': 'Asia', 'K': 'Asia', 'L': 'Asia', 'M': 'Asia', 'N': 'Asia',
    'P': 'Asia', 'R': 'Asia',
    'S': 'Europe', 'T': 'Europe', 'U': 'Europe', 'V': 'Europe', 'W': 'Europe',
    'X': 'Europe', 'Y': 'Europe', 'Z': 'Europe',
    '1': 'North America', '2': 'North America', '3': 'North America',
    '4': 'North America', '5': 'North America',
    '6': 'Oceania', '7': 'Oceania',
    '8': 'South America', '9': 'South America',
}

# First character -> primary country (fallback when no 2-char override applies).
_COUNTRY_PRIMARY = {
    '1': 'United States', '4': 'United States', '5': 'United States',
    '2': 'Canada', '3': 'Mexico',
    '6': 'Australia', '7': 'New Zealand',
    '8': 'Argentina', '9': 'Brazil',
    'J': 'Japan', 'K': 'South Korea', 'L': 'China', 'M': 'Thailand',
    'N': 'Turkey', 'P': 'Philippines', 'R': 'Taiwan',
    'S': 'United Kingdom', 'T': 'Czech Republic', 'U': 'Romania',
    'V': 'France', 'W': 'Germany', 'X': 'Russia', 'Y': 'Sweden', 'Z': 'Italy',
    'A': 'South Africa', 'B': 'Angola', 'C': 'Benin', 'D': 'Egypt',
    'E': 'Ethiopia', 'F': 'Ghana', 'G': 'Unknown (Africa)', 'H': 'Unknown (Africa)',
}

# Two-character WMI prefixes that refine the 1-char country guess.
_COUNTRY_OVERRIDES = {
    '3X': 'Costa Rica', '3Y': 'Costa Rica', '3Z': 'Costa Rica',
    '8F': 'Chile',
    '9F': 'Colombia',
    'KA': 'Sri Lanka',
    'MA': 'India', 'MF': 'Indonesia',
    'PL': 'Malaysia', 'PF': 'Singapore',
    'VA': 'Austria', 'VS': 'Spain',
    'YF': 'Finland', 'YV': 'Belgium',
    'ZS': 'Slovenia',
    'SU': 'Poland',
    'TR': 'Hungary',
}

# Small embedded WMI -> manufacturer table for common makes.
_MANUFACTURERS = {
    # Honda / Acura
    '1HG': 'Honda (USA)', '2HG': 'Honda (Canada)', 'JHM': 'Honda (Japan)',
    '5FN': 'Honda (USA)', 'SHS': 'Honda (UK)',
    '19U': 'Acura (USA)', '2HN': 'Acura (Canada)', 'JH4': 'Acura (Japan)',
    # Toyota / Lexus
    '1NX': 'Toyota (NUMMI)', '2T1': 'Toyota (Canada)', '4T1': 'Toyota (USA)',
    '4T3': 'Toyota (USA)', '5TD': 'Toyota (USA)', '5YF': 'Toyota (USA)',
    'JT1': 'Toyota (Japan)', 'JT2': 'Toyota (Japan)', 'JTD': 'Toyota (Japan)',
    'JTE': 'Toyota (Japan)', 'JTK': 'Toyota (Japan)',
    '2T2': 'Lexus (Canada)', 'JT8': 'Lexus (Japan)', 'JTJ': 'Lexus (Japan)',
    # Ford / Lincoln
    '1FA': 'Ford (USA)', '1FB': 'Ford (USA)', '1FC': 'Ford (USA)',
    '1FD': 'Ford (USA)', '1FM': 'Ford (USA)', '1FT': 'Ford (USA)',
    '2FM': 'Ford (Canada)', '3FA': 'Ford (Mexico)', '1ZV': 'Ford Mustang (USA)',
    '1LN': 'Lincoln (USA)', '2LN': 'Lincoln (Canada)', '5LM': 'Lincoln (USA)',
    # General Motors
    '1G1': 'Chevrolet (USA)', '1G2': 'Pontiac (USA)', '1G3': 'Oldsmobile (USA)',
    '1G4': 'Buick (USA)', '1G6': 'Cadillac (USA)', '1G8': 'Saturn (USA)',
    '1GC': 'Chevrolet Truck (USA)', '1GK': 'GMC (USA)', '1GT': 'GMC (USA)',
    '2G1': 'Chevrolet (Canada)', '2G2': 'Pontiac (Canada)',
    'KL1': 'Chevrolet (GM Korea)',
    # Chrysler / FCA / Stellantis
    '1C3': 'Chrysler (USA)', '1C4': 'Chrysler (USA)', '1C6': 'Ram (USA)',
    '2C3': 'Chrysler (Canada)', '1B3': 'Dodge (USA)', '2B3': 'Dodge (Canada)',
    '1J4': 'Jeep (USA)', '1J8': 'Jeep (USA)',
    # Nissan / Infiniti
    '1N4': 'Nissan (USA)', '1N6': 'Nissan (USA)', '3N1': 'Nissan (Mexico)',
    '5N1': 'Nissan (USA)', 'JN1': 'Nissan (Japan)', 'JN8': 'Nissan (Japan)',
    # Hyundai / Kia
    '5NP': 'Hyundai (USA)', 'KMH': 'Hyundai (Korea)', 'KM8': 'Hyundai (Korea)',
    'KNA': 'Kia (Korea)', 'KND': 'Kia (Korea)',
    '5XY': 'Kia (USA)', '5XX': 'Kia (USA)',
    # German makes
    'WBA': 'BMW (Germany)', 'WBS': 'BMW M (Germany)', 'WBX': 'BMW (Germany)',
    '4US': 'BMW (USA)', '5UX': 'BMW (USA)',
    'WA1': 'Audi (Germany)', 'WAU': 'Audi (Germany)', 'WUA': 'Audi (Germany)',
    'WDB': 'Mercedes-Benz (Germany)', 'WDD': 'Mercedes-Benz (Germany)',
    '4JG': 'Mercedes-Benz (USA)',
    'WVG': 'Volkswagen (Germany)', 'WVW': 'Volkswagen (Germany)',
    '1VW': 'Volkswagen (USA)', '3VW': 'Volkswagen (Mexico)',
    'WP0': 'Porsche (Germany)', 'WP1': 'Porsche (Germany)',
    # Swedish / British / Italian / French / Czech
    'YV1': 'Volvo (Sweden)', 'YV4': 'Volvo (Sweden)', '4V4': 'Volvo (USA)',
    'SAL': 'Land Rover (UK)', 'SAJ': 'Jaguar (UK)', 'SJA': 'Jaguar (UK)',
    'ZFF': 'Ferrari (Italy)', 'ZAM': 'Maserati (Italy)',
    'ZAR': 'Alfa Romeo (Italy)', 'ZAS': 'Alfa Romeo (Italy)',
    'VF1': 'Renault (France)', 'VF3': 'Peugeot (France)',
    'TMB': 'Skoda (Czech Republic)',
    # Japanese independents
    'JF1': 'Subaru (Japan)', 'JF2': 'Subaru (Japan)',
    '4S3': 'Subaru (USA)', '4S4': 'Subaru (USA)',
    'JM1': 'Mazda (Japan)', '1YV': 'Mazda (USA)', '4F2': 'Mazda (USA)',
    '4A3': 'Mitsubishi (USA)', '1M8': 'Mitsubishi (USA)',
    'JA3': 'Mitsubishi (Japan)', 'JA4': 'Mitsubishi (Japan)',
    '6MM': 'Mitsubishi (Australia)',
    'JS1': 'Suzuki (Japan)',
    # Tesla
    '5YJ': 'Tesla (USA)', '7SA': 'Tesla (USA)',
}


def _country_for(wmi):
    """Resolve a country from the WMI: 2-char override first, then 1-char."""
    prefix2 = wmi[:2]
    if prefix2 in _COUNTRY_OVERRIDES:
        return _COUNTRY_OVERRIDES[prefix2]
    return _COUNTRY_PRIMARY.get(wmi[0], 'Unknown')


# ---------------------------------------------------------------------------
# Model-year table (position 10)
# ---------------------------------------------------------------------------

# The 30 valid model-year codes in cycle order. The cycle starts at 1980 (A)
# and repeats every 30 years, so each code maps to base and base+30.
_YEAR_CODES = [
    ('A', 1980), ('B', 1981), ('C', 1982), ('D', 1983), ('E', 1984),
    ('F', 1985), ('G', 1986), ('H', 1987), ('J', 1988), ('K', 1989),
    ('L', 1990), ('M', 1991), ('N', 1992), ('P', 1993), ('R', 1994),
    ('S', 1995), ('T', 1996), ('V', 1997), ('W', 1998), ('X', 1999),
    ('Y', 2000), ('1', 2001), ('2', 2002), ('3', 2003), ('4', 2004),
    ('5', 2005), ('6', 2006), ('7', 2007), ('8', 2008), ('9', 2009),
]

# Fast lookup: code -> base year (1980-2009). U, Z, and 0 are NOT valid codes.
_YEAR_BY_CODE = {code: base for code, base in _YEAR_CODES}


def _years_for_code(code):
    """Return the possible years for a model-year code (base and base+30)."""
    base = _YEAR_BY_CODE.get(code)
    if base is None:
        return None
    return [base, base + 30]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _validate_structure(vin):
    """Check length + allowed characters. Returns a list of error messages."""
    errors = []
    if len(vin) != 17:
        errors.append("VIN must be exactly 17 characters (got %d)" % len(vin))
        return errors
    for i, ch in enumerate(vin):
        if ch in 'IOQ':
            errors.append("invalid character %r at position %d (I, O, Q are never used)"
                          % (ch, i + 1))
        elif ch.islower():
            # Report the lowercase problem once, concisely, then stop scanning.
            errors.append("VIN must be uppercase (found lowercase letter at position %d)"
                          % (i + 1))
            break
        elif not (ch.isdigit() or ('A' <= ch <= 'Z')):
            errors.append("invalid character %r at position %d (must be A-Z or 0-9)"
                          % (ch, i + 1))
    return errors


def _validate_vin(vin):
    """Full validation: structure AND the 49 CFR 565 check digit."""
    errors = _validate_structure(vin)
    if errors:
        return errors
    expected = _expected_check_digit(vin)
    if vin[8] != expected:
        errors.append("check digit mismatch: position 9 is %r but should be %r"
                      % (vin[8], expected))
    return errors


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _print_result(payload, text_lines, fmt):
    """Print a result as indented JSON or as aligned text lines."""
    if fmt == 'json':
        print(json.dumps(payload, indent=2))
    else:
        for line in text_lines:
            print(line)


def _fail(message, fmt):
    """Report an error to stderr and return exit code 1 (CI-friendly)."""
    if fmt == 'json':
        print(json.dumps({"error": message}), file=sys.stderr)
    else:
        print("Error: " + message, file=sys.stderr)
    return 1


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------

def cmd_check(args):
    """check VIN — validate structure and check digit; nonzero exit on failure."""
    vin = args.vin
    errors = _validate_vin(vin)
    if errors:
        # Join every failure into one clear stderr message.
        return _fail("; ".join(errors), args.format)
    expected = _expected_check_digit(vin)
    payload = {"vin": vin, "valid": True, "check_digit": expected}
    text_lines = [
        "VALID: %s" % vin,
        "Check digit (position 9): %s" % expected,
    ]
    _print_result(payload, text_lines, args.format)
    return 0


def cmd_decode(args):
    """decode VIN — report WMI region/country, manufacturer, year, plant, serial."""
    vin = args.vin
    errors = _validate_structure(vin)
    if errors:
        return _fail("; ".join(errors), args.format)
    wmi = vin[:3]
    region = _REGIONS.get(wmi[0], 'Unknown')
    country = _country_for(wmi)
    manufacturer = _MANUFACTURERS.get(wmi, 'Unknown manufacturer')
    years = _years_for_code(vin[9])
    check_ok = (vin[8] == _expected_check_digit(vin))
    model_year_txt = " / ".join(str(y) for y in years) if years else "unknown"
    payload = {
        "vin": vin,
        "wmi": wmi,
        "region": region,
        "country": country,
        "manufacturer": manufacturer,
        "model_year_code": vin[9],
        "model_years": years if years else None,
        "plant_code": vin[10],
        "serial": vin[11:],
        "check_digit_ok": check_ok,
    }
    text_lines = [
        "VIN:          %s" % vin,
        "WMI:          %s" % wmi,
        "Region:       %s" % region,
        "Country:      %s" % country,
        "Manufacturer: %s" % manufacturer,
        "Model year:   %s (code %s)" % (model_year_txt, vin[9]),
        "Plant code:   %s" % vin[10],
        "Serial:       %s" % vin[11:],
        "Check digit:  %s (%s)" % (vin[8], "valid" if check_ok else "invalid"),
    ]
    _print_result(payload, text_lines, args.format)
    return 0


def cmd_years(args):
    """years — list all 30 valid model-year codes and their years."""
    rows = [{"code": code, "years": [base, base + 30]}
            for code, base in _YEAR_CODES]
    if args.format == 'json':
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            ys = " / ".join(str(y) for y in row["years"])
            print("%-4s %s" % (row["code"], ys))
    return 0


# ---------------------------------------------------------------------------
# Parser + entry point
# ---------------------------------------------------------------------------

def build_parser():
    """Build the argparse parser with a shared --format parent."""
    # Shared parent: --format works before AND after the subcommand. SUPPRESS
    # means the attribute is only set when the flag is actually passed, so a
    # subparser never clobbers a top-level --format value with a new default.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=["text", "json"],
                        default=argparse.SUPPRESS, help="Output format (text or json)")

    parser = argparse.ArgumentParser(
        prog="Vin_Check",
        description=_DESCRIPTION,
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    sp = sub.add_parser("check", parents=[common],
                        help="Validate a 17-character VIN (structure + check digit)")
    sp.add_argument("vin", help="The 17-character VIN to validate")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("decode", parents=[common],
                        help="Decode WMI region/country, manufacturer, year, plant, serial")
    sp.add_argument("vin", help="The 17-character VIN to decode")
    sp.set_defaults(func=cmd_decode)

    sp = sub.add_parser("years", parents=[common],
                        help="List valid model-year codes and their years")
    sp.set_defaults(func=cmd_years)

    return parser


def main(argv=None):
    """Parse once, resolve the --format fallback, dispatch to the handler."""
    args = build_parser().parse_args(argv)
    args.format = getattr(args, "format", None) or "text"  # fallback when absent
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
