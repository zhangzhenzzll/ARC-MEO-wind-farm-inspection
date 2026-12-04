# Closed-loop simulation-in-hardware (SIH) experiment on a Pixhawk 6C — protocol

Status: fixed before any run on the autopilot (2026-11-24). The SHA-256 hashes of the
route file and of every script are listed in section 8. Any change after the first run is
logged as an amendment (section 9) and reported.

## 1 Purpose and scope

Reviewer 2, comment 8 (and partly comment 3) asks whether ARC-MEO plans can be executed
by a real autopilot and how the method behaves in a closed loop.

This experiment executes one route of a stored ARC-MEO plan on a **Pixhawk 6C flight
controller running PX4 in SIH mode** (simulation-in-hardware). In this mode, the following
run on the real board in real time:

- the PX4 estimator;
- the position and attitude controllers;
- the mission/navigator logic;
- the MAVLink link.

The following are simulated inside the autopilot by PX4's SIH module:

- the vehicle's rigid-body dynamics;
- the sensors;
- the wind (first-order drag).

The ground station runs the closed loop:

- telemetry;
- digital-twin energy;
- prediction and trigger;
- replanning;
- in-flight mission upload.

The experiment **does not** show any of the following:

- flight of the paper's 6.3 kg airframe;
- real propulsion power;
- real sensors, radio or battery;
- turbulence or wake effects;
- multi-UAV deconfliction.

Energy is therefore a model-based digital twin, using the planner's power law applied to the measured motion. The SIH vehicle is PX4's 1 kg reference quadrotor. Its translational drag is reduced (SIH_KDV = 0.2) so that it can hold 9 m/s ground speed in 12 m/s wind. Its kinematic limits are set to the planner's values:

- cruise 9 m/s;
- climb 3 m/s;
- descent 2 m/s.

## 2 Set-up

| Item | Value |
|---|---|
| Autopilot | Pixhawk 6C, PX4 stable release >= v1.14 flashed by QGroundControl (SIH wind parameters do not exist in v1.13); version recorded in each run's log |
| Airframe | "SIH Quadcopter X" (SYS_AUTOSTART 1100, SYS_HITL 2) |
| Link | USB (MAVSDK-Python 3.10.2, `serial://COMx:57600`); QGroundControl closed during runs |
| Home | SIH_LOC_LAT0/LON0/H0 = support S6 of the route (40.8080117 N, -76.3055131 E, 512.44 m AMSL) |
| Written by `--setup` | SIH_KDV 0.2; SIH_WIND_N/E nominal (0, -5) = 5 m/s from 270 deg; MPC_XY_CRUISE 9; MPC_XY_VEL_MAX 12; MPC_Z_VEL_MAX_UP 3; MPC_Z_VEL_MAX_DN 2; MPC_TKO_SPEED 3; EKF2_GPS_DELAY 0; COM_RC_IN_MODE 4; NAV_RCL_ACT 0; NAV_DLL_ACT 0; MIS_DIST_1WP 0; MIS_DIST_WPS 0 (parameters absent in the installed PX4 version are logged and skipped) |
| SIH wind convention | `v_air = v + (SIH_WIND_N, SIH_WIND_E)` (PX4 sih.cpp), so the parameters are the velocity the wind comes FROM: N = s cos(theta), E = s sin(theta); SIH re-reads them on every parameter update, so they can be changed in flight without resetting the vehicle. |
| Terrain | SIH ground is flat at H0, so planned altitudes are flown as `z_AMSL - H0 + 89.2 m`. The 89.2 m offset keeps the lowest planned point 15 m above the flat SIH ground. Sortie times and energies exclude the offset climb and descent; the planned 35 m take-off climb and the planned final descent are added from the twin. |

## 3 Route and events

The rules below were fixed in `hil_export_route.py` before any run.

- **Plan:** Locust Ridge, N = 156, layout 0, run 1, ARC-MEO v5, evaluator v3 (`revision_run_v3/S1/N156_l0_r01.csv`).
  - The plan has 12 routes of 13 tasks each.
  - The route is the **binding route**, i.e. the route with the highest nominal twin energy utilisation. This is route 5 (support S6; tasks at turbines T10, T12 and T13).
  - Its utilisation is:
    - 0.755 under the planner's cost matrices;
    - 0.741 under the twin on the exported geometry;
    - 0.824 under the execution-aware twin (section 4).
- **Geometry:** evaluator-v3 geometry, unchanged:
  - terrain-library paths;
  - verified access paths;
  - verified same-turbine moves.
  - Polylines are simplified with RDP at 2 m, which changes the twin energy by 0.02 %.
  - The result is 92 mission waypoints.
- **Event time:** both events occur 2 s after arrival at task ceil(13/3) = 5 (position 4).
- **W (wind event):** the SIH wind is set to 12 m/s from 240 deg.
  - 12 m/s is the edge of the envelope reported in the paper.
  - 240 deg is the direction that maximises the predicted energy of this route.
  - The twin receives the new wind after a fixed 10 s latency, emulating a farm SCADA/met-mast feed.
  - Offline prediction: the open-loop continuation uses 0.998 of E_usable. This is above the 0.95 trigger level, so a replan is expected.
- **B (battery-health event):** the BMS reports that the usable energy has fallen to 70 % of nominal.
  - Offline prediction: the open-loop continuation uses 1.18 of the reduced capacity.
  - The rule keeps 4 of the 8 remaining tasks and lands at S6, using 0.94 of the reduced capacity.
  - The battery event is virtual: there is no flight battery on the bench.
- **Landing supports for replanning:** the route's own support plus the supports that host no UAV in this plan (S4, S10, S11, S14).

## 4 Closed-loop rule

**Monitoring loop (5 Hz).** Each cycle computes:

1. local position from telemetry;
2. twin power `P = max((P_h sqrt(1.225/rho) + 0.5 rho C_D A |v_xy - w|^3 + m g v_z k + P_av)/eta, P_min)`, with
   - `k = 0.12` in descent, `k = 1` otherwise;
   - `P = 610 W` while holding at a viewpoint.

   The power is integrated with the measured time step.

**Prediction (1 Hz).** Each prediction gives:

- energy used so far;
- the twin cost of the remaining active plan under the latest wind estimate.

The prediction is **execution-aware**: each segment also respects the autopilot's vertical speed limits, `dt = max(h/9, |dz|/v_z)`. The planner's convention ignores these limits on horizontal legs.

**Trigger.** The loop triggers when either of these holds:

- predicted energy > 0.95 E_cap;
- predicted time > 0.95 T_max (T_max = 1800 s).

The cool-down is 20 s and at most 3 replans are allowed per run.

**Replanning:**

1. Pause the mission (HOLD).
2. Enumerate the options:
   - keep the first k of the remaining tasks in planned order, for k = all ... 0;
   - finish the current inspection first;
   - land at any landing support.
3. Keep the options whose predicted energy ≤ 0.95 E_cap and predicted time ≤ 0.95 T_max.
4. Choose the largest k, then the lowest energy.
5. Upload the new mission in flight, set the current item to 0 and resume.

Dropped tasks are reported as returned to the dispatcher.

## 5 Runs and metrics

**Planned runs:**

- N × 3: nominal;
- W × 3: wind event;
- B × 3: battery event.

Each run lasts about 23 min in real time. If time is short, the minimum is N × 1, W × 1 and B × 2. The optional run B-open × 1 has the same event with monitoring only.

**Counterfactual for B.** The open-loop outcome under B is computed from the N runs: their measured twin energy divided by the reduced capacity. This requires no extra run.

**Metrics per run** (`hil_analyze.py`):

- completion: tasks inspected out of 13, dropped tasks, landing support;
- twin energy at touchdown divided by the E_cap in force;
- sortie time (offset-free), compared with:
  - the planner (1240 s);
  - the twin (1174 s);
  - the execution-aware twin (1317 s);
- per-leg executed vs planned transit time, compared with the planner matrices and with the execution-aware twin;
- 3-D cross-track error to the active polyline, using transit samples only: RMS, p95 and maximum;
- loop latencies:
  - event → trigger;
  - trigger → decision;
  - decision → upload complete;
  - trigger → mission resumed.

**Success criteria** (declared now; every run is reported, including aborted ones):

1. N: all 13 tasks are inspected, there is no trigger, and twin energy ≤ E_usable.
2. W: a trigger fires after the SCADA update, and the UAV lands at a landing support with twin energy ≤ E_usable.
3. B: a trigger fires within 2 s of the event, and the UAV lands with twin energy ≤ the reduced capacity. The counterfactual from the N runs exceeds the reduced capacity.
4. Report the following, with no threshold:
   - the sortie-time gap to the planner;
   - the cross-track error;
   - the loop latency.

## 6 Pre-run software checks (done)

- `hil_twin.path_cost` equals `terrain_candidate.path_cost` of the project on the exported polylines (absolute error 0 J).
- Mock closed loop (`tests/test_mock_sih.py`): this uses a kinematic vehicle with PX4-like mission semantics and virtual time; it is not a result. It completed N, W, B and B-open:
  - N: 13/13 tasks, 0.80 of E_usable;
  - W: replanned once and landed at 0.93;
  - B: replanned once, kept 5 of 8 tasks, landed at 0.93 of the reduced capacity;
  - B-open: 1.145 of the reduced capacity.

## 7 Known limitations to be reported with the results

- SIH is not a flight test. The dynamics are those of the 1 kg SIH reference quadrotor, with reduced drag.
- Energy is the twin, not measured power.
- The wind is steady with first-order drag only.
- The battery event is virtual.
- The ground is flat, which is why the altitude offset is used.
- The run covers a single route of a 12-UAV plan, so there is no inter-UAV interaction. The landing supports are restricted to supports not used by other UAVs.

## 8 Frozen files (SHA-256)

See `HIL_FROZEN_SHA256.txt`.

## 9 Amendments

**A1 (2026-11-24, before any run result was inspected; run N1 was in progress).**

- **Run count.** The required set is reduced to N × 1, W × 1 and B × 1. Repetitions (runs 2–3) are optional.
  - Reason: available bench time.
  - SIH with a steady wind is close to deterministic (only simulated sensor noise differs between runs), so repetitions mainly show repeatability.
  - Success criteria are unchanged. Every run that is started is reported.
- **Home-reset safety check.** Before arming, if the SIH vehicle is more than 20 m from the home support (e.g. a previous run landed elsewhere), the runner nudges and restores SIH_LOC_H0 so that SIH re-initialises the vehicle at home.
  - This changes no metric.
- **One-click script.** `RUN_ALL_N1_W1_B1.bat` runs N1, W1 and B1 in sequence and skips a run whose `events.json` already exists.

**A2 (2026-11-24, after run N_01; before any W or B run).**

**What N_01 showed** (reported in full as the first, pre-A2 run):

- PX4 1.18 on the Pixhawk 6C completed 12 of 13 tasks.
- The twin energy was 1498 kJ, i.e. 104 % of E_usable.
- The loop triggered at t = 1013 s and dropped task 12 (the last two replans had no feasible option).
- Executed transit legs were 30–40 % slower than the execution-aware twin, for example:
  - take-off → task 0: 331 s vs 238 s;
  - return leg: 486 s vs 362 s.
- About 25 s per long leg came from a configuration error: in mission mode PX4 limits vertical speed with `MPC_Z_V_AUTO_UP/DN`, not `MPC_Z_VEL_MAX_UP/DN`. As a result, the vehicle descended at the default 1.5 m/s instead of the 2 m/s fixed in section 1.
- The rest (about 3 s per pass-through waypoint) is the autopilot's acceleration and cornering at the 22–34 waypoints of a terrain-following leg. This is a genuine execution effect.

**Changes in A2:**

1. **Bug fix.** Set `MPC_Z_V_AUTO_UP = 3` and `MPC_Z_V_AUTO_DN = 2` (before every run and in `--setup`).
2. **Bug fix.** The sortie time used for the trigger excludes the SIH altitude-offset climb: `T_used = t - t_takeoff_point + T_takeoff(planned)`. This makes the time accounting consistent with the energy accounting.
3. **Design change: online calibration of the prediction.**
   - After every completed transit leg, `kappa = Σ executed / Σ twin-predicted` (execution-aware, κ = 1) transit time, clipped to [1, 2]. It is used once the predicted total is ≥ 30 s.
   - The remaining transit time is multiplied by κ, and the extra time is costed at hover power.
   - κ starts at 1. No value is carried over from N_01.
   - Reason: a closed loop whose predictor is systematically optimistic reacts too late. N_01 shows this: the first trigger came when the remaining options were already insufficient.

**Unchanged:** route, events, margin (0.95), replanning rule and success criteria.

**Runs after A2:** N (run 2), W (run 1) and B (run 1), run by `RUN_ALL_A2_N2_W1_B1.bat`, which replaces `RUN_ALL_N1_W1_B1.bat`. N_01 is reported as the pre-A2 run.

Mock test with a 3 s per-waypoint penalty (software check only):

| Scenario | Trigger | κ at trigger | Tasks completed | Landing energy |
|---|---|---|---|---|
| N | after the first leg | 1.23 | 12/13 | 0.93 of E_usable |
| W | — | — | 10/13 | 0.93 |
| B | — | — | 5/13 | 0.99 of the reduced capacity |


**A3 (2026-11-25, after the A2 runs).** A run crashed with `KeyError: 'None'` in `hil_core.new_items` at t = 906 s. The crash happened when a trigger fired while the active plan had no viewpoint left, i.e. on the final leg to the support. The decision task was then `None`, and the runner tried to build a replanned mission from it.

Changes:

- **Fix.** On the final leg, a trigger is logged as `trigger_final_leg` and the mission is neither paused nor changed, because there is no task left to drop.
- **Fix.** Any other replanning failure is logged, the active mission is resumed, and monitoring continues.
- **Pause timing.** The mission is now paused only after a new plan exists. Before, it was paused before the options were computed.

The crashed run is reported as an incomplete run, with its partial `telemetry.csv` and console output. The same scenario is repeated as run 2 with `RUN_A3_REMAINING.bat`. Route, events, margin, κ calibration and success criteria are unchanged.

**A4 (2026-11-25, during the A3 runs).** `RUN_A3_REMAINING.bat` found that neither W_01 nor B_01 had finished. W_01 is the run that crashed at t = 906 s (A3).

W_02 then started away from the home support, because W_01 had landed elsewhere after the crash. The A1 reset (nudging SIH_LOC_H0) did not bring the vehicle back to the home support. The take-off point condition, which required being within 5 m of the 3-D take-off point, was therefore met only at the end of the flight, so the monitoring loop never became active (twin energy 15 kJ). **W_02 is invalid** and is reported with this reason.

B_02 started on the home support and ran with the loop active.

Changes:

- A run now **aborts before arming** if the vehicle is more than 20 m from the home support. The operator power-cycles the autopilot, which makes SIH place the vehicle at SIH_LOC_LAT0/LON0, and restarts the run. The A1 H0 nudge is removed.
- Take-off is detected by altitude only: in air and within 3 m of the planned take-off altitude.

W is repeated as **W_03** (`RUN_A4_W3.bat`). Nothing else changes.

**A5 (2026-11-25, after B_02; registered before scenario Bcal is run).** B_02 used the pre-registered battery event (usable energy down to 70 %). It ended 5/13 with twin energy at 1.128 of the reduced capacity. No feasible option existed at the event, because by then the real execution (κ ≈ 1.37) had used more energy than the event design assumed. The event had been chosen with the uncalibrated (κ = 1) model.

With κ = 1.37, the calibrated twin predicts an outcome of 1.09 of the reduced capacity for the same event (observed: 1.128). **B_02 remains the pre-registered B result and is reported as such** (criterion 3 not met).

**Added scenario Bcal (supplementary, labelled post hoc).** Same route, event time and loop as B. The event magnitude is re-derived with the selection rule of section 3, using the measured execution factor:

- **Rule:** take the most severe usable-energy factor, in 0.05 steps from 0.70 to 0.95, for which the closed-loop rule with κ = 1.37 predicts a feasible option at the event point. The prediction assumes no earlier replan.
- **Offline predictions (`hil_core`, κ = 1.37):**

| Usable-energy factor | Feasible option | Tasks kept (of the remaining 8) | Predicted landing energy / reduced capacity |
|---|---|---|---|
| 0.70 | none | 0 | 1.09 |
| 0.75 | none | 0 | 1.02 |
| 0.80 | none | 0 | 0.95 (just above the 0.95 threshold) |
| **0.85** | **yes** | **2** | **0.94** |
| 0.90 | yes | 5 | 0.93 |

- **Selected factor: 0.85**, stored as `BCAL_CAP_FACTOR` in `hil_closed_loop.py`.
- **Success criterion (as B):** a trigger fires within 2 s of the event, and the vehicle lands with twin energy ≤ 0.85 E_usable.
- **Runs:** one run (Bcal_01), reported whatever the outcome, next to B_02 and never in place of it.
- **Mock check** (software only, 3 s per-waypoint penalty): 10/13 tasks, 0.90 of the reduced capacity.
