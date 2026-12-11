# imu_module (retired 2026-12-10)

Plug-in LSM6DSO32 board in the GY-521 outline, made so the IMU could be swapped for an MPU6050 GY-521 on the
pod's 1x8 socket.

Retired because JLC lists the LSM6DSO32 (C1864162) and the LSM6DSO (C2655100) as Standard-only, which pushed
this board off Economic assembly (+$61 for the batch). The IMU is now an LSM6DSV (C41785564, Economic)
soldered on the unit_pod. The GY-521 socket stays on the pod as an optional MPU6050 fallback, behind an INT
select solder jumper.

The files here are the last version (LSM6DSO edit, 2026-12-10). The generator code was removed from
tools/gen_unit_pod.py and tools/gen_unit_pod_pcb.py; see git history (commit 39fd98b) to regenerate.
