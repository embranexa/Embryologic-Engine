"""Approved-parts lookup (Hardware/shared/pcb/parts.csv) for generators, BOM audit and checks.

parts.csv columns:
  key           unique id used by generators, e.g. R_10k_0603, U_AP2112K-3.3
  category      R, C, L, LED, D, Q, U, J, SW, F, Y, RN
  symbol        KiCad symbol lib:name (used by blocks.Emitter)
  value         schematic Value field (what the generator writes)
  footprint     KiCad footprint (lib:name)
  mpn, manufacturer, lcsc
  jlc_class     basic | preferred | extended (JLC assembly library; basic and preferred carry no feeder fee)
  stock_jlc     JLC stock and the date it was read, e.g. "24277749 @2026-10-15" (from the jlcparts database)
  status        approved | candidate (proposed, unverified) | replace (works but too expensive /
                long lead) | verify (values or part unconfirmed)
  price_ref_usd last known unit price + source, e.g. "3.612 PCBWay q2 2026-12"
  used_in       boards using it (space separated)
  replaces      key this part is meant to replace (for candidates)
  notes
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.normpath(os.path.join(HERE, '..', 'parts.csv'))


def load(path=CSV):
    with open(path, newline='') as fh:
        return [{k: (v or '').strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def by_key(lib=None):
    return {r['key']: r for r in (lib or load())}


def get(key, lib=None):
    """Row for `key`; KeyError if the part is not approved-listed (forces every part through parts.csv)."""
    d = by_key(lib)
    if key not in d:
        raise KeyError(f'{key!r} not in parts.csv')
    return d[key]


def match(lib, value, footprint, mpn=''):
    """Find the parts.csv row for a placed schematic part. Prefers an exact MPN hit; else value + footprint
    (skipping candidate rows so a proposal never shadows the part actually used)."""
    live = [r for r in lib if r['status'] != 'candidate']
    if mpn:
        for r in live:
            if r['mpn'] == mpn:
                return r
    for r in live:
        if r['value'] == value and r['footprint'] == footprint:
            return r
    return None
