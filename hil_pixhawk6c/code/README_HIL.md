# Closed-loop simulation-in-hardware test (Pixhawk 6C, PX4 v1.18 SIH)

Protocol, events, criteria and amendments A1-A5: `HIL_PROTOCOL.md`. Frozen checksums: `HIL_FROZEN_SHA256.txt`.

1. `0_INSTALL.bat` installs the Python dependencies (`requirements.txt`, MAVSDK).
2. Flash PX4 v1.18 to the Pixhawk 6C, select airframe 1100 (SIH quadcopter X) and connect by USB.
3. `1_SETUP_PARAMS.bat` sets the SIH and mission parameters of the protocol.
4. `2_RUN_NOMINAL.bat`, `3_RUN_WIND_EVENT.bat`, `4_RUN_BATTERY_EVENT.bat` run the scenarios
   (the `RUN_A*` files reproduce the run sequence after each amendment); `5_ANALYZE.bat` builds Table SXXIII and Fig. S7.
5. `9_MOCK_TEST_no_hardware.bat` runs the loop against a mock vehicle without hardware.

Telemetry and summaries of every run, valid or not, are in `../runs/`.
