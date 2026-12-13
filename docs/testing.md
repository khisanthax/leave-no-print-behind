# Reproduce the controlled validation

Use a disposable Linux host or WSL environment. The lab uses a real Klippy process, a Linux-process MCU with zero GPIO configured, test kinematics and real Moonraker endpoints bound to loopback. Heat and probe commands terminate at test counters. The normal Klippy toolhead handles simulated moves. Each invocation creates private PTYs, sockets, configuration, data, HOME and Git fixtures. The runner installs LNPB using its normal installer inside the temporary fixture.

Prerequisites are Git, GCC, Make, Python 3.12 with venv, Linux development headers where a dependency requires compilation, and libsodium. The native Mainsail check additionally needs Playwright with Chromium. No system service is installed. The committed test suite stores its upstream pins below.

```sh
# Run from the LNPB checkout. mktemp creates a new lab for this invocation.
LAB=$(mktemp -d)
git clone https://github.com/Klipper3d/klipper.git "$LAB/klipper"
git -C "$LAB/klipper" checkout --detach 9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247
git clone https://github.com/Arksine/moonraker.git "$LAB/moonraker"
git -C "$LAB/moonraker" checkout --detach 73e8d797660c157ba5740820bef4238c5537e731
python3 -m venv "$LAB/env"
python3 -m venv "$LAB/moon-env"
"$LAB/env/bin/pip" install -r "$LAB/klipper/scripts/klippy-requirements.txt"
"$LAB/moon-env/bin/pip" install -r "$LAB/moonraker/scripts/moonraker-requirements.txt" -r requirements.txt requests
cp "$LAB/klipper/test/configs/linuxprocess.config" "$LAB/klipper/.config"
make -C "$LAB/klipper" olddefconfig
make -C "$LAB/klipper" -j2

"$LAB/moon-env/bin/python" -m unittest discover -s tests -t . -v
"$LAB/moon-env/bin/python" -m tests.stack "$LAB"
"$LAB/moon-env/bin/python" -m tests.workflow "$LAB"
"$LAB/moon-env/bin/python" -m tests.qualification "$LAB"
"$LAB/moon-env/bin/python" -m tests.install "$LAB"
"$LAB/moon-env/bin/python" -m tests.reliability "$LAB"
"$LAB/moon-env/bin/python" -m tests.updater "$LAB"
OPENBLAS_NUM_THREADS=1 "$LAB/moon-env/bin/python" -m tests.benchmark --check
```

The compatibility run uses Klipper v0.13.0 at `61c0c8d2ef40340781835dd53fb04cc7a454e37a` and the same Linux-process MCU build procedure. A separate `$LAB/moonraker-env/bin/python`, when present, runs Moonraker with its own dependency set. The vision worker and harness always use `$LAB/moon-env/bin/python`. This permits testing Moonraker v0.9.3 at `71f9e677b81afcc6b99dd5002f595025c38edc7b` with its pinned Python 3.11 environment alongside the Python 3.12 worker.

For native UI coverage, extract the released Mainsail v2.19.0 ZIP into `$LAB/mainsail-dist`. The tested archive SHA-256 is `c4d9d96f89851c6ae0709c2f20725447f3fe8c57cf193869b0083441bd93378a`. Install Playwright and Chromium into the development environment, then run `python -m tests.ui "$LAB"` using the harness interpreter. WSL can select an existing Windows Playwright interpreter with `--browser-python /mnt/c/.../python.exe`. The runner gives the browser only its own loopback URLs. [Mainsail release](https://github.com/mainsail-crew/mainsail/releases/tag/v2.19.0)

Run timing-sensitive suites separately on constrained hosts. The native suite retains the most recent failure logs in the supplied lab directory under `last-*.log`. The benchmark emits JSON counts, environment versions and CPU-side timings. Resource tests report elapsed worker time and its Linux process memory high-water mark. Keep physical pilot observations in a separate report.

`tests.install` builds a disposable local Git origin and checkout. It installs current dependencies from pip in a temporary venv. Supply `--venv-python /path/to/python` if the harness interpreter lacks ensurepip. It uses real service processes without systemd. Unit tests mock the service-provider branch. `tests.workflow` uses the primary stack with the native idle timeout, stock motor-disable handler and pin-free kinematics. `tests.qualification` checks manual and legacy capture, restoration, approval retirement and combined coverage. `tests.ui` installs from a local origin, reads the setup route printed by the installer, proxies it under Mainsail and uses isolated fixture controls only for scene changes, simulated power cycles and observations. It also accepts `--venv-python`. Its pilot approval is a fixture action only. The browser uses real Mainsail assets and a same-origin setup route backed by Moonraker. The idle test uses three seconds in the browser fixture. Test via the intended host reverse proxy during the approved pilot.

The [software regression workflow](../.github/workflows/verify.yml) runs the unit suite and compares synthetic counts and seeds to the original baseline. The benchmark checks both bed-only decisions and the additional region comparison. The JSON key `with_scene` is retained for comparison with previous runs. Its pair timings include only bed analysis. Separate tests target background motion, projected views, partial coverage, exposure, stale authority, paired faults and retries. The native stacks and browser require the isolated lab above. See [current results](regions.md).

For focused challenges use `python -m unittest tests.test_regions tests.test_visual tests.test_protocol` in the harness environment. The regional tests use projected cameras and deliberately change source pixels on either side of the same boundary. The visual tests exercise the worker with synthetic snapshots. The qualification harness changes simulated motion between preview and capture, challenges stale requests and changes only one saved map. The browser suite performs two fresh installations. To isolate a failure append `--views 1` or `--views 2` to the UI command. It uses touch taps, pointer drags and ordinary Mainsail controls, checks the saved layout after each capture, and counts the operator's actions separately from test fixture changes.

To reproduce the original background failure, use a disposable archive of `3cde873` with its original setup driver. In its simulated camera renderer, draw a bright orange ellipse across x 0–13 and y 110–138 in the 480 × 360 overhead image. Move the ellipse down by 23 times the frame number modulo three after commissioning. Keep the plate unchanged. The browser should encounter a hold where it expects a silent start. For the revised behavior see the `background` scene in [the current fixture](../tests/ui.py) and [the corresponding worker test](../tests/test_regions.py).

To check the original historical distribution, run `python3 -m tests.bundle /path/to/leave-no-print-behind-v0.1.0-rc.1.bundle` with a Python installation that can create a venv. This clones the tag, installs the default worker dependencies, activates a local Git mirror for managed updates, uninstalls the instance and verifies restoration of its original configurations.

### Fixed camera challenges

Run `python -m tests.fixed_views` to print paired outcomes by category, then `python -m unittest tests.test_fixed_views tests.test_cameras`. The two-view challenge uses the image comparator only. The shared gap deliberately prevents physical qualification. For the independent seam-offset check, instantiate both `FixedView` directions with three rows, then four, and evaluate each part at x = .33 and .67 and y = .48, .50 and .52 with `outcome`. Keep [simulated results](fixed-views.md) separate from real placements.

### Camera changes

Run `python -m unittest tests.test_cameras tests.test_freshness tests.test_compare` for acquisition contracts, smooth JPEG fixtures, glare across camera projections, motion, calibrated noise, low-contrast rails, texture replacement and recovery. Then run the complete lab above. The original 864-decision benchmark tests the strict comparator. It cannot qualify the new path by itself. See the [camera study](camera-acceptance.md) for independent challenges and limitations.

For a private repeat, record original bytes, decoded image hashes, capture fields and the condition independently of the detector. Split by session and placement before testing. Reserve at least one interval after any correction. Run the same projection, scene extraction and `worker.check_view` on disjoint pairs. Preserve the common physical grid for glare even with implicit full coverage. Run `worker.match` across cameras only for a single coherent arrangement. Count incomplete pairs, motion, blind regions and stable changes separately. A second angle or adjacent video frame is not another placement. Do not check in photographs, endpoint information or derived archives.

## Local lighting regression

Run `python -m unittest tests.test_background tests.test_structure tests.test_lighting tests.test_archive` alongside the camera and comparison tests. Run `python -m tests.illumination` and `python -m tests.illumination --seed 4` for the two published development panels. Both exercises render synthetic JPEG pairs in memory and call the real worker comparison. The report is diagnostic. Inspect the miss, disturbance, quality, lost coverage and empty rows even when the process exits successfully. The full occupied denominator includes cases with failed controls. Only the secondary table conditions on a matched empty control.

Check mixed reference types and reader behavior on downgrade as well as upgrade. A version without local lighting support must refuse format 4. A current worker must retain the approved comparison selection. A pre-sampling worker must refuse format 5. Exercise dense and point-sampled views in a mixed archive, including recapture of a single position. Run `python -m unittest tests.test_sampling tests.test_lighting` for [texture, hardware and reflection regressions](robustness.md). Keep the original timing limits. Run deadline-sensitive native, unit and browser checks separately from heavy image batches. Test shifts beyond the blur scale, near-equal luminance color differences and dark or translucent silhouettes across multiple placements. Use new time intervals and placements for independent validation. See [observations and limits](lighting.md).
