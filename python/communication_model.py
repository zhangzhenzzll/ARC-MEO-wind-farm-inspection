"""Deterministic terrain-aware wireless model for the operational scenario.

The model is intentionally compact and reproducible.  It is not presented as a
site-calibrated RF digital twin: terrain line-of-sight is derived from the real
DEM, while radio constants are documented simulation assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from windfarm_model import Scene


@dataclass(frozen=True)
class RadioParameters:
    carrier_frequency_GHz: float = 2.4
    bandwidth_MHz: float = 20.0
    transmit_power_dBm: float = 27.0
    antenna_gain_dBi: float = 4.0
    noise_figure_dB: float = 7.0
    pathloss_exponent_los: float = 2.15
    pathloss_exponent_nlos: float = 2.75
    terrain_nlos_penalty_dB: float = 14.0
    implementation_efficiency: float = 0.55
    base_antenna_height_m: float = 18.0
    base_backhaul_range_m: float = 1_850.0
    base_backhaul_min_rate_Mbps: float = 2.0
    terrain_clearance_m: float = 3.0


@dataclass
class CommunicationLibrary:
    task_rate_Mbps: np.ndarray
    task_rssi_dBm: np.ndarray
    task_los: np.ndarray
    base_rate_Mbps: np.ndarray
    base_rssi_dBm: np.ndarray
    base_los: np.ndarray
    base_link_available: np.ndarray
    radio: RadioParameters


def _terrain_height(scene: Scene, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Bilinear interpolation on the regular local-coordinate DEM."""
    col = np.interp(x, scene.dem_x, np.arange(len(scene.dem_x)))
    row = np.interp(y, scene.dem_y, np.arange(len(scene.dem_y)))
    c0 = np.clip(np.floor(col).astype(int), 0, len(scene.dem_x) - 2)
    r0 = np.clip(np.floor(row).astype(int), 0, len(scene.dem_y) - 2)
    fx = col - c0
    fy = row - r0
    return (
        scene.dem_z[r0, c0] * (1 - fx) * (1 - fy)
        + scene.dem_z[r0, c0 + 1] * fx * (1 - fy)
        + scene.dem_z[r0 + 1, c0] * (1 - fx) * fy
        + scene.dem_z[r0 + 1, c0 + 1] * fx * fy
    )


def _link(
    scene: Scene,
    start_xy: np.ndarray,
    start_z: float,
    end_xy: np.ndarray,
    end_z: float,
    radio: RadioParameters,
) -> tuple[float, float, bool, float]:
    horizontal = float(np.linalg.norm(end_xy - start_xy))
    distance = max(1.0, math.hypot(horizontal, end_z - start_z))
    samples = max(16, int(horizontal / 25.0))
    fraction = np.linspace(0.02, 0.98, samples)
    x = start_xy[0] + fraction * (end_xy[0] - start_xy[0])
    y = start_xy[1] + fraction * (end_xy[1] - start_xy[1])
    direct_z = start_z + fraction * (end_z - start_z)
    terrain = _terrain_height(scene, x, y)
    los = bool(np.all(terrain + radio.terrain_clearance_m < direct_z))

    reference_loss = (
        32.44
        + 20.0 * math.log10(radio.carrier_frequency_GHz * 1000.0)
        - 60.0
    )
    exponent = (
        radio.pathloss_exponent_los if los else radio.pathloss_exponent_nlos
    )
    pathloss = reference_loss + 10.0 * exponent * math.log10(distance)
    if not los:
        pathloss += radio.terrain_nlos_penalty_dB
    rssi = (
        radio.transmit_power_dBm
        + 2.0 * radio.antenna_gain_dBi
        - pathloss
    )
    noise = (
        -174.0
        + 10.0 * math.log10(radio.bandwidth_MHz * 1e6)
        + radio.noise_figure_dB
    )
    snr_linear = 10.0 ** ((rssi - noise) / 10.0)
    rate = (
        radio.implementation_efficiency
        * radio.bandwidth_MHz
        * math.log2(1.0 + snr_linear)
    )
    return rate, rssi, los, distance


def build_communication_library(
    scene: Scene, radio: RadioParameters | None = None
) -> CommunicationLibrary:
    radio = radio or RadioParameters()
    n_bases = len(scene.candidate_ids)
    n_tasks = len(scene.turbine_ids)
    task_rate = np.zeros((n_bases, n_tasks))
    task_rssi = np.zeros_like(task_rate)
    task_los = np.zeros_like(task_rate, dtype=bool)

    base_z = scene.candidate_elevation_m + radio.base_antenna_height_m
    task_z = scene.turbine_elevation_m + np.asarray(
        [float(row["t_hh"]) for row in scene.turbine_attributes]
    )
    for base in range(n_bases):
        for task in range(n_tasks):
            rate, rssi, los, _ = _link(
                scene,
                scene.candidate_xy[base],
                float(base_z[base]),
                scene.turbine_xy[task],
                float(task_z[task]),
                radio,
            )
            task_rate[base, task] = rate
            task_rssi[base, task] = rssi
            task_los[base, task] = los

    base_rate = np.zeros((n_bases, n_bases))
    base_rssi = np.zeros_like(base_rate)
    base_los = np.eye(n_bases, dtype=bool)
    base_link = np.eye(n_bases, dtype=bool)
    for first in range(n_bases):
        for second in range(first + 1, n_bases):
            rate, rssi, los, distance = _link(
                scene,
                scene.candidate_xy[first],
                float(base_z[first]),
                scene.candidate_xy[second],
                float(base_z[second]),
                radio,
            )
            base_rate[first, second] = base_rate[second, first] = rate
            base_rssi[first, second] = base_rssi[second, first] = rssi
            base_los[first, second] = base_los[second, first] = los
            available = (
                distance <= radio.base_backhaul_range_m
                and rate >= radio.base_backhaul_min_rate_Mbps
            )
            base_link[first, second] = base_link[second, first] = available
    return CommunicationLibrary(
        task_rate,
        task_rssi,
        task_los,
        base_rate,
        base_rssi,
        base_los,
        base_link,
        radio,
    )
