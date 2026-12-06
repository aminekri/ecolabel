"""Footprint of one generation: energy, CO2 and water from seconds of generation.

This is the paper's Eq. 1-2 ("How Hungry is AI?", Jegham et al.), as implemented in notebook 02.  With the expected
seconds taken as the average over the 5 latency-percentile pairs it reproduces the dataset's own energy (median ratio
1.004; 0.983 with medians only), see ``host_factors.json -> formula_check``:

    kW_min = GPU_kW * U_min + nonGPU_kW * U_non        kW_max = GPU_kW * U_max + nonGPU_kW * U_non
    E_min/max = seconds / 3600 * kW * PUE * 1000        (Wh)       E = (E_min + E_max) / 2  ("Combined")
    CO2 (g)   = E * CIF                                 Water (mL) = E / PUE * WUE_site + E * WUE_source

``engine_logic.js`` (extension) is the JS twin of this file: keep the two in sync.
"""
from __future__ import annotations

from .config import SITE_HOST, TABLES

HOSTS: dict = TABLES["host_factors"]["hosts"]
POWER: dict = TABLES["host_factors"]["power"]


def _host_and_power(host: str, size: str) -> tuple[dict, dict]:
    if host not in HOSTS:
        raise KeyError(f"unknown host {host!r}; known hosts: {sorted(HOSTS)}")
    h = HOSTS[host]
    key = f"{h['hardware']}|{size}"
    if key not in POWER:
        raise KeyError(f"no power profile for {key!r}; known: {sorted(POWER)}")
    return h, POWER[key]


def _convert(energy_wh: float, h: dict) -> tuple[float, float]:
    """Energy (Wh) -> (CO2 g, water mL) with the host's CIF, PUE and WUE."""
    co2_g = energy_wh * h["cif"]
    water_ml = energy_wh / h["pue"] * h["wue_site"] + energy_wh * h["wue_source"]
    return co2_g, water_ml


def footprint(seconds: float, host: str, size: str = "Large") -> dict:
    """Footprint of ``seconds`` of generation on ``host`` (a key of host_factors.json) and size class.

    Returns energy_wh / co2_g / water_ml (the "Combined" 50/50 estimate) plus ``*_range`` = (min, max)
    from the min and max GPU-utilisation scenarios.
    """
    if seconds < 0:
        raise ValueError("seconds must be >= 0")
    h, p = _host_and_power(host, size)
    kw_min = p["gpu_kw"] * p["u_min"] + p["non_kw"] * p["u_non"]
    kw_max = p["gpu_kw"] * p["u_max"] + p["non_kw"] * p["u_non"]
    e_min = seconds / 3600 * kw_min * h["pue"] * 1000
    e_max = seconds / 3600 * kw_max * h["pue"] * 1000
    e = (e_min + e_max) / 2
    co2_min, water_min = _convert(e_min, h)
    co2_max, water_max = _convert(e_max, h)
    co2, water = _convert(e, h)
    return {
        "energy_wh": e, "energy_range": (e_min, e_max),
        "co2_g": co2, "co2_range": (co2_min, co2_max),
        "water_ml": water, "water_range": (water_min, water_max),
    }


def site_footprint(seconds: float, site: str) -> dict:
    """``footprint`` for a chat site (``chatgpt`` -> Azure / Large, see config.SITE_HOST)."""
    host, size = SITE_HOST[site]
    return footprint(seconds, host, size)
