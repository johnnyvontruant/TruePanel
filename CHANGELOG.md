# Changelog

All notable TruePanel changes are recorded here.

TruePanel follows semantic versioning. Stable release tags use the form `vMAJOR.MINOR.PATCH`; release-candidate tags use `vMAJOR.MINOR.PATCH-rcN`.

## [Unreleased]

Work toward **TruePanel 2.0.0**: features become installable modules, so a
new install can start with the core and add only what fits the NAS.

### Fixed

- A file that was already on both the NAS and the USB drive could stay listed
  as waiting after a check that found nothing to copy, and deleting it from
  the NAS later would have copied it back. The check now records it as synced.
- A TrueNAS update no longer wipes TruePanel's memory. Loadmaster's sync
  records, temperature history, logbook and drive identities were kept in
  `/var/lib/truepanel` on the system drive, which each TrueNAS update starts
  afresh, so every USB drive went back to "First sync pending". They now live
  beside the install on the storage pool (`TruePanel-data`). Existing records
  are moved automatically the next time TruePanel starts.
- Downloads that arrived while you were away no longer vanish from the
  dashboard. Cargo Bay only listed the last 24 hours, so anything older
  dropped off whether or not it had reached a USB drive. Loadmaster now
  lists every file waiting to be copied, however old, and Cargo Bay shows
  the same count and which drives to plug in.
- An unexpected error can no longer stop Loadmaster noticing arrivals until
  the next restart. The page shows when the list was last checked.
- The drive-failure guide no longer says USB copies are "up to date" when
  TruePanel can't actually tell.
- A drive that was wearing out while its pool was still online showed every
  repair step as already confirmed, including "swap the drive" and
  "rebuild". Steps now complete only once the old drive has been replaced or
  dropped out. A drive is also no longer taken for a replacement when the
  old drive's serial isn't known.
- The fault card's main button ("See your next step" / "Show me how to fix
  it") was blank in the Flightdeck skin because its text matched its fill.
- Flight Logs no longer floats over the page, where it could cover "Hide
  details". It now sits in a Records strip above the footer.

### Added

- Start a sync from Mission Control with a PIN. Set one on the NAS with
  `python3 -m truepanel.loadmaster pin`, and the Loadmaster page gets its
  Start sync button, even with `remote_start: false`. Start, Stop, Eject,
  Rescan and Adopt then all ask for the PIN. Five wrong tries lock the page
  out for 5 minutes, then longer. The Copy button on the NAS never needs it.
- The drive-failure guide now stops you picking the wrong disk. TrueNAS lists
  every unused disk by letter and size only, so a USB backup drive that's
  still plugged in looks just like the new drive, and choosing it would erase
  the backup. The guide names any USB drive to unplug first, then gives the
  new drive's letter, model and last four serial characters to check against
  its label. It also warns against Add VDEV and Add To Pool.
- Home Assistant Link, an optional module. Home Assistant can read the NAS's
  status, a problem sensor and key readings, enough to turn a light red on a
  fault. Read-only, with no add-on or broker needed. The setup text is ready
  to paste at `/home-assistant`. See `docs/HOME_ASSISTANT.md`.
- Monthly Logbook (`/logbook`). One printable page per month: time watched,
  alerts, hottest drive, storage growth, USB backups and a daily temperature
  chart. TruePanel now keeps one small record per day for three years, so a
  month can be written up long after the detailed readings are deleted. See
  `docs/LOGBOOK.md`.
- Flightdeck instruments. CPU, memory, hottest drive and network are now
  round gauges with caution and warning arcs, and the drive bays are drawn as
  the six trays on the front of the NAS, each with its light, temperature and
  status. The System Resources card is replaced by the gauges in this skin.
- Phone Alerts, an optional module. Faults are sent to your phone through
  ntfy (free, no account) with what's wrong, what it affects and the first
  step. One message per fault, one when it's fixed, quiet hours that
  critical faults ignore, and a test button at `/alerts`. Off until you set
  it up. See `docs/PHONE_ALERTS.md`.
- Choose your features. The new Modules page (`/modules`, linked at the
  bottom of Mission Control) lists every feature with what it adds and
  needs, and handles requirements for you. The same choices are available
  from `truepanel modules setup / add / remove / set / preset`, and in the
  installer through a menu, `--preset` or `--modules`. Saves touch only the
  `modules:` section, keep your comments and make a backup.
- The front panel follows the installed module list: fan control, bay
  lights, buzzer, LCD trend pages and Loadmaster stay off when their module
  isn't installed.
- Flightdeck wear marks. Panels now look like they have done some flying:
  chipped corners and edges, screwdriver marks, faint scratches and polished
  LCD keys. `/?wear=new`, `/?wear=used` (default) and `/?wear=veteran` pick
  the amount per browser. Marks sit behind text, use neutral tones only, and
  never appear on annunciators or fault displays. See
  `docs/FLIGHTDECK_SKIN.md`.
- Module catalog (`truepanel/modules/`), the first 2.0 step. Every feature
  is now described once: what it does, what it adds, what it requires, and
  its tier (Core, Recommended, Optional, Developer). Core is the LCD Flight
  Deck, Mission Control, Health & Fault View, Telemetry History, Flight
  Recorder and the install/maintenance tools. Presets: Essentials,
  Recommended, Everything. Read-only `truepanel modules list / show /
  validate`. A new `modules: installed:` list in `truepanel.yaml` records
  the choice; without it every feature stays installed, so existing
  installs are unchanged. Removing a module will unhook it rather than
  delete its code. See `docs/MODULES.md`.
- Mission Control honours the installed module list. For a module that
  isn't installed, its API routes and scripts answer 404
  `module_not_installed`, its companion scripts aren't loaded, its panels
  are hidden, its section is left out of `/api/v1/status`, and its
  background work (Sonarr/Radarr polling, VPN container checks, activity
  providers, AEGIS) doesn't run. AEGIS code is no longer imported unless
  Reliability Intelligence is installed. `/api/v1/status` now carries a
  `modules` object listing what's installed. Loadmaster stays off
  everywhere unless its module is installed. Legacy configurations (no
  `modules:` section) are unchanged.

### Changed

- Module catalog: Lifeline moves into the core Health & Fault View
  module, because the fault view and health snapshot use it to name a
  failed drive and gate its replacement checklist. Guided Recovery is now
  the Pathfinder workflow alone. The VPN module is renamed Download VPN
  Status and correctly describes the qBittorrent/Gluetun check it
  performs.
- Flightdeck skin, phase 1 (`flightdeck-skin.js`). Mission Control is now
  drawn as a hardware instrument panel. Every section is a screwed-in panel,
  every button is a raised key, and annunciators stay dark when normal and
  light amber or red when something needs you. New Master WARNING and Master
  CAUTION keys in the top bar light from the existing subsystem states and
  can be pressed to acknowledge. The theme toggle becomes Day/Night lighting.
  The virtual LCD keys read BACK and NEXT, and the left key reads EJECT while
  Loadmaster owns the panel. Fonts (Barlow Condensed, Chivo, Chivo Mono,
  SIL OFL 1.1) are vendored and served from `/fonts/` so nothing loads from
  the internet. Presentation only: no ids, handlers or API calls change.
  `/?skin=classic` restores the previous look per browser. See
  `docs/FLIGHTDECK_SKIN.md`.

## [1.5.0-rc1] - 2026-11-11

TruePanel 1.5.0-rc1 is the first candidate for the 1.5 line. Its headline is
a plain-language fault view: one headline, what is wrong, what it affects,
what is protecting you, and a guided replacement checklist backed by the
TrueNAS and QNAP procedures. It also adds a read-only Flight Recorder and
carries fixes for Loadmaster's activity log, Fintek fan-controller startup
and the Mission Control card layout.

### Added

- Friendly fault view (`fault-view.js`). Faults now open with one plain
  headline, then "What's wrong", "What it affects" and "What's protecting
  you", a drive-bay picture, and a step-by-step replacement guide backed by
  the TrueNAS Replacing Disks page and the QNAP TVS-x71 hardware manual.
  TruePanel ticks off the steps it can see for itself; the rest can be ticked
  in the browser, which never clears a safety gate. When nothing is wrong the
  same spot shows an all-clear summary. (#265)
- The fault view follows Mission Control's modes: Pilot shows the headline,
  three summary tiles and only the next step; Flight Engineer shows the full
  guide and the Technical details drawer. "Hide details" folds the card to a
  single line with the next step, remembered per fault, and the status light
  for the faulted subsystem jumps straight to it. The virtual front panel
  stays at the top of the page.
- The failed drive's bay, model and serial suffix come from the active
  Lifeline session and the bay mirror, so a drive that has stopped responding
  is still named instead of showing "unknown". (#265)
- Flight Recorder: a rotating, human-readable event log at
  `/var/lib/truepanel/logs/flight.log` recording new alerts, buzzer
  activations and Loadmaster tone requests. Read it with
  `python -m truepanel.flight_logs` or the searchable Flight Logs overlay in
  Mission Control (`/api/v1/flight-logs`, read-only). Recording is fail-open:
  a write failure never blocks an alert or hardware action. (#255)

### Changed

- System Health, Flight Director, the AEGIS / Checkride view, Watchtower and
  the advisory banner now live in a "Technical details" drawer under the new
  fault view. They are moved, not removed, and keep updating as before.
  (#265)
- Mission Control keeps command, preflight and Current Activity cards full
  width, groups CPU and memory with the live telemetry cards, and shows the
  active incident summary once with full reasoning behind a disclosure.
  (#171)

### Fixed

- Loadmaster's Sonarr/Radarr activity log read only the newest 100 history
  records per poll; a larger burst between polls was silently cut. It now
  pages back to its bookmark (up to 2,000 records) and logs a visible
  "Log gap" entry if a backlog is larger still. Sync decisions were never
  affected. (#266)
- Mission Control's hottest drive is identified from its own telemetry,
  including NVMe ties, and is no longer attributed to an unrelated incident
  bay. (#171)
- Host fan runtime waits, within a bound, for a Fintek controller that
  appears late at boot instead of failing at startup; it still fails closed
  if the controller never appears. (#170)

### Documentation

- `docs/LOADMASTER.md` explains `cursors.json` (the Sonarr/Radarr history
  bookmark, safe to delete), `capacity.jsonl` and `servarr_poll_seconds`.
  (#267)

## [1.4.0] - 2026-10-31

TruePanel 1.4.0 is the stable release of the 1.4 line. It promotes
1.4.0-rc1 without product changes after the candidate ran on BattleStation
from 2026-10-27 with both services active, no restarts and no logged errors.
See `docs/RELEASE_1.4.0.md`.

### Changed

- Product version is `1.4.0`; the release contract now requires a stable
  version with no prerelease suffix.

### Documentation

- Loadmaster front-panel screens added to the LCD gallery and to
  `docs/LOADMASTER.md`, rendered from the real screen code.
- README release status and Loadmaster highlights updated for 1.4.0.

## [1.4.0-rc1] - 2026-10-27

TruePanel 1.4.0-rc1 is the first candidate for the 1.4 line. Its headline is
Loadmaster, rebuilt and proven on BattleStation across all six media drives,
plus guarded-upgrade changes that make every deployment show what it will
change and which commit is running. It supersedes 1.3.1-rc1, whose fixes it
includes.

### Added

- Loadmaster (`truepanel/loadmaster/`): plug in a USB drive, press Copy (or
  Start sync in Mission Control), unplug. USB drives mirror their NAS
  folders, new drive files come to the NAS, newest wins on conflicts, and
  replaced NAS files are moved to `.loadmaster-replaced` rather than deleted.
  Verified, resumable copies; front-panel screens; a Mission Control card
  with per-drive status and activity; Sonarr/Radarr activity log. Disabled
  by default. See `docs/LOADMASTER.md`. (#223)
- Loadmaster holds instead of guessing: two unsynced versions of a file,
  a title already in another NAS folder, extra versions, and protected
  folders (`protected:` per drive). Mission Control shows the full plan
  for review before a sync. (#225, #226, #231)
- `python3 -m truepanel.loadmaster selftest` checks the whole setup on the
  NAS; `--hardware` adds a drive write test and a Copy button read. (#232)
- PC-speaker tones for Loadmaster state changes, with quiet hours. (#233)
- Drive health and space: each plug-in records size, free space and SMART
  (read through USB bridges), and Mission Control forecasts when a drive
  will fill. (#239, #243)
- Copy-button-only mode (`loadmaster.remote_start: false`): Mission
  Control can review and confirm, only the front-panel button starts a
  sync. (#241)
- Build stamp: staging records the commit and a fingerprint of every file;
  `truepanel version` and `verify` report the deployed commit and warn
  about files changed outside the guarded upgrade. (#236, #238)
- Guarded upgrade: `--stage-only` lists exactly what promotion would
  change and smoke-tests the stage with the deployment's own Python;
  `cleanup --set-aside-unsafe` moves refused assets aside instead of
  stopping. (#237, #240)

### Fixed

- Loadmaster on exFAT: case-insensitive paths, names exFAT cannot store,
  and macOS `Icon\r` files. (#225, #228)
- USB drives are found when `lsblk` prints a flat list. (#227)
- A first sync that is already in step records its baseline. (#229)
- The self-test no longer fails Sonarr/Radarr while they report new
  activity ("ok (1 new)").
- Receipts record how each file was published; TruePanel restarts cleanly
  when a restart interrupts an LCD write. (#235)
- Mission Control network telemetry after the TrueNAS bridge migration.
  (#220)

### Removed

- First-generation Loadmaster (Cargo Bay cartridge planning, backlog
  observer and GPIO75 confirmation, #188-#198), replaced by Loadmaster v2.
  (#222)

## [1.3.1-rc1] - 2026-10-03

TruePanel 1.3.1-rc1 is a focused maintenance candidate for the 1.3 line.
It improves storage telemetry completeness, bay-state truthfulness, LED
behavior, operator verification, and Mission Control status visibility
without expanding hardware or storage authority.

### Fixed

- Restored drive-temperature telemetry for all active drives, including Bay 6.
- Restored SMART telemetry for all active drives, including Bay 6.
- Added an unresolved-pool-member warning to Bay Mirror without guessing
  physical bay identity.
- Corrected transient storage-bay LED latching.
- Reconciled thermal bay LED behavior while preserving genuine critical
  physical indications.

### Added

- Added operator chassis verification to Preflight.
- Added a read-only VPN status annunciator to Mission Control.

### Safety

- Storage identity remains fail-closed.
- Logical ZFS evidence cannot invent a physical bay assignment.
- Bay Mirror exposes only privacy-safe unresolved-member state.
- No new destructive storage or hardware-control authority is introduced.

### Validated

- Drive-temperature population was live-verified on BattleStation.
- SMART population was live-verified on BattleStation.
- Bay Mirror live validation confirmed an unresolved `HDDs` / `UNAVAIL`
  member while preserving independent physical-bay state.
- GitHub CI passed for each merged maintenance fix before deployment.


## [1.3.0] - 2026-08-30

The post-1.2 development line extends TruePanel from health visibility into
guided, evidence-backed recovery and predictive reliability.

### Added

- Added Project Pathfinder's universal guided-recovery contract, durable
  recovery sessions, Recovery Command Deck, machine-verification state, and
  recovery timeline.
- Added Project Lifeline's fail-closed recovery handoff for
  replacement-worthy SMART evidence joined to verified storage identity.
- Added supported TrueNAS `POSTINIT` persistence for the `i2c-dev` module,
  with managed-task verification, uninstall ownership protection, and reboot
  validation on BattleStation.
- Added Project ORACLE adaptive baselines, trend and anomaly states,
  cross-signal correlation, Ghost Mode primitives, and slow-degradation
  HoloDeck scenarios.
- Added Project AEGIS as a read-only reliability layer with a universal
  Recovery Coverage Matrix, probable-cause correlation, request-independent
  predictive sampling, verification rehearsals, Black Box evidence capture,
  and a mobile-first Reliability view.
- Added Project HANGAR as TruePanel's permanent experiment archive: a
  packaged `registry.json`, CI-enforced dossier completeness, and four
  generated states (`FUTURE`, `IN_PROGRESS`, `COMPLETED`, `FAILED`) covering
  every experiment run to date.
- Added the first Project FLIGHT DIRECTOR vertical slice around the
  fan-degradation shared-cooling scenario: an Incident Time Machine, a
  causal hardware map, a safe-operating-envelope forecast, deterministic
  what-if HoloDeck rehearsals, a repair-verification signature, and
  automatic HANGAR dossier generation.
- Added Project GLASS COCKPIT, an evidence-led Mission Control layout
  informed by a 100-interface benchmark study (consumer, operations
  console, NAS, design-system, visualization, and human-factors sources).
  Mission Control now leads with a persistent Now / Why / Safest Move /
  Proof command strip, groups cooling/storage/redundancy telemetry by
  operator decision rather than by data source, and moves secondary
  evidence into disclosure while keeping active safety information visible.
- Added an Apple Human Interface Guidelines-inspired visual system for
  Mission Control: a light/dark mode toggle (system-preference aware, with
  a manual override), translucent blurred "glass" cards over a fixed
  mesh-gradient backdrop, and a restructured Flight Manual card that leads
  with diagnosis and the immediate-action checklist and moves raw SMART
  evidence and readiness gates behind a collapsed technical-details drawer.
  No element ids, classes, or JavaScript behavior changed — only the
  stylesheet and a small number of hardcoded colors that now resolve
  through the shared theme variables.

### Changed

- Critical SMART findings now escalate into a storage-specific Lifeline path
  rather than stopping at a generic warning.
- Mission Control can present one probable shared cause while retaining every
  contributing component alert and its evidence.
- Recovery trust now requires a declared detector, complete guidance arc,
  fault-specific verifier, deterministic regression coverage, and a passed
  fault-present-to-recovered rehearsal.
- AEGIS, HANGAR, Flight Director, and GLASS COCKPIT are now deployed and
  live-validated on the reference BattleStation installation. Documentation
  previously described AEGIS as accepted but undeployed; that is no longer
  the case as of this line.
- Flight Director's HoloDeck reference-rehearsal evidence is now explicitly
  scoped away from any real active incident. A live BattleStation incident
  (critical SMART evidence on a front-bay drive) surfaced a defect where
  deterministic lab-fixture guidance could be read as if it applied to that
  incident; the fix requires an exact active-incident ID match before
  Flight Director guidance presents itself as operationally relevant, and
  synthetic evidence now labels itself "HoloDeck reference rehearsal — Not
  this incident."

### Safety

- Pathfinder, Lifeline, ORACLE, and AEGIS do not gain destructive storage or
  hardware-control authority.
- ORACLE statistical drift cannot invent a production hard fault.
- AEGIS correlation cannot hide or delete contributing alerts and remains
  explicitly read-only.
- HANGAR and Flight Director are documentation, correlation, and rehearsal
  surfaces only; neither gains hardware, storage, or service-control
  authority, and Flight Director's `control_authority` field is verified
  `false` in the live deployment.
- TrueNAS boot persistence uses the supported Init/Shutdown Scripts middleware
  contract rather than generic appliance filesystem configuration.
- ORACLE baseline learning is bounded to one sample per telemetry interval and
  cannot be accelerated by dashboard request volume.
- SMART recovery remains fail-closed until critical SMART evidence is clear
  and the independently observed ZFS member state is explicitly `ONLINE`.

### Validated

- The supported `i2c-dev` POSTINIT task survived a full BattleStation reboot;
  the module and `/dev/i2c-0` returned automatically while both application
  services remained healthy and physical LCD buttons continued to work.
- The AEGIS shared-cooling HoloDeck scenario identified the probable shared
  cause 27 samples before the first isolated lab threshold, reduced two
  terminal alerts to one operator incident, passed recovery rehearsal, and
  preserved two privacy-sanitized Black Box frames.
- PR #78 passed formal review and authoritative GitHub Actions run 1116:
  2,348 tests passed, installed-wheel smoke passed, and regressions cover
  request-independent sampling plus SMART/ZFS recovery verification.
- HANGAR, Flight Director, and GLASS COCKPIT were merged to `main` (PR #93,
  #94, #95) and deployed to BattleStation through the guarded upgrade
  lifecycle: staged, validated, promoted, with a retained rollback
  generation and zero post-promotion service errors.
- Post-deployment live smoke confirmed both services active, the packaged
  HANGAR registry loading with 14 experiments and zero validation gaps, the
  Recovery Coverage Matrix at 8/8 trusted with 0 gaps, and Mission Control
  serving the GLASS COCKPIT and Flight Director assets.
- A genuine live incident (critical SMART evidence on BattleStation bay 3)
  became the deployment's first real-world validation: Mission Control
  correctly kept the incident prominent despite SMART reporting `PASSED`
  and ZFS reporting `ONLINE`, and the incident inspection directly surfaced
  the reference-rehearsal scoping defect fixed in PR #96 (main at
  `43dca73`).

## [1.2.0] - 2026-08-19

TruePanel 1.2.0 graduates the validated RC3 tree to a stable release and
adds Mission Control Preflight as the final operator-facing release feature.
The RC1 through RC3 history below preserves the detailed lifecycle,
Mission Control, HoloDeck, and Black Box development record.

### Added

- Added on-demand Mission Control Preflight reporting for Host, Storage,
  Cooling, Front Panel, and Safety Interlocks.
- Added READY / REVIEW / HOLD projection while preserving non-blocking
  review items instead of hiding them behind an overall ready state.
- Added a downloadable privacy-safe compatibility support bundle from
  Mission Control.

### Safety

- Preflight remains passive and read-only and does not grant hardware-control
  authority.
- Support bundles continue to exclude hostnames, IP addresses, hardware
  serials, WWIDs, MAC addresses, usernames, configuration secrets, and pool
  contents.
- Automatic thermal control remains deliberately unarmed.

### Validated

- The final Preflight integration passed 2,045 canonical tests on the
  reference development environment before stable promotion.
- Live BattleStation validation reported `READY` / `SUPPORTED` with 14 PASS,
  2 REVIEW, and 0 FAIL checks while both TruePanel services remained active.
- The live support-bundle endpoint returned HTTP 200, omitted the reference
  host's hostname and all detected non-loopback IP addresses, and emitted a
  single `Cache-Control: no-store` response header.
- Mission Control Preflight completed live visual and operator-flow review on
  the reference QNAP TVS-671.

## [1.2.0-rc3] - 2026-08-18

TruePanel 1.2.0 RC3 adds HoloDeck, a deterministic whole-stack digital
twin, and the Black Box incident toolchain to the validated RC2
lifecycle and Mission Control foundation.

### Added

- Added deterministic BattleStation host fixtures, scenario playback,
  bounded fault injection, invariant evaluation, and read-only Mission
  Control snapshots through HoloDeck.
- Added sanitized Black Box recording, deterministic replay, sessions,
  fault mutation, compatibility analysis, narration, and Mission
  Control adapters.
- Added the data-only Incident Compiler, which minimizes recordings into
  reproducible regression artifacts without generating executable code.
- Added a packaged `truepanel` console entry point and an installed-wheel
  smoke test that runs outside the source checkout.

### Changed

- Host construction and web snapshots now accept explicit simulated
  providers while production selection remains one-way and unchanged.
- HoloDeck imports are lazy so ordinary version, verification, LCD, and
  Mission Control commands do not load the simulation runtime.
- GitHub Actions now builds a wheel, installs it into a fresh environment,
  and exercises HoloDeck run, injection, checking, replay, and compilation.

### Safety

- Black Box replay is bounded to 10,000 nonblank frames, 64 MiB of total
  input, and 256 KiB per frame before decoding or materialization.
- HoloDeck clocks and scenario timestamps reject non-finite values;
  scenarios and command work are bounded before execution.
- HoloDeck rejects protected runtime paths and aliases beneath `/dev`,
  `/etc`, `/proc`, `/run`, `/sys`, and `/var`.
- Simulated Host Agent control uses in-memory ownership, status, and
  execution with no fan-command server or production hardware authority.

### Validated

- The combined RC2 and HoloDeck tree passed the canonical GitHub Actions
  test job and the installed-wheel smoke job.
- Local integration validation passed 2,033 canonical tests and 114
  release-critical and HoloDeck-focused tests.
- BattleStation passed 25 production-isolation contracts against the exact
  RC3 integration commit while both live service identities remained
  unchanged.
- The protected live deployment fingerprint remained identical across
  257 files before and after HoloDeck run, fault injection, invariant
  checking, replay, and incident compilation.

## [1.2.0-rc2] - 2026-08-17

TruePanel 1.2.0 RC2 combines the hardened lifecycle foundation from
RC1 with trustworthy network telemetry, read-only Health Intelligence,
a refined Virtual Front Panel, and a clearer Mission Control cockpit.

### Added

- Added passive per-interface network throughput telemetry using
  kernel RX/TX counters and monotonic sampling.
- Added friendly Ethernet Port and Tailscale identification across
  Mission Control and the physical LCD while preserving kernel
  interface names for diagnostics.
- Added conservative Health Intelligence for cooling, thermal,
  storage, network, front-panel, and TruePanel service state.
- Added cached, read-only observation of the LCD and Mission Control
  systemd services.
- Added a full-width System Health command layer with normalized
  subsystem states and honest unknown-state reporting.
- Added compact cooling instruments for temperature, active profile,
  recommendation, readiness, fan speed, and PWM state.

### Changed

- Refined the Virtual Front Panel with deeper blue, restrained
  dot-matrix texture, tighter spacing, and crisp white glyphs.
- Reorganized Mission Control around current operating condition and
  operator decisions.
- Moved commissioning, fan-control, and thermal history into a
  collapsed diagnostics drawer while keeping live controls visible.
- Guarded promotion now bootstraps the managed `bin/truepanel` CLI
  wrapper when upgrading legacy deployments that predate it.

### Safety

- Network, health, and service observation remain read-only.
- No endpoint, configuration write, hardware command, service action,
  or control authority was added.
- Automatic thermal control remains deliberately unarmed.

### Validated

- Network telemetry and Health Intelligence passed focused regression
  coverage and live BattleStation verification.
- Virtual LCD and cockpit changes passed complete GitHub Actions checks.
- Live cockpit visual QA found no clipping, duplicate identifiers,
  unintended advisories, or control regressions.

## [1.2.0-rc1] - 2026-08-13

- Harden guarded upgrade promotion so invalid backup paths are rejected before any backup copy begins; document the required sibling `.truepanel-backup-` naming contract.
- Preserve installer-owned `bin/` artifacts during stage promotion so `bin/truepanel` survives source synchronization while retained backups remain able to restore the wrapper.
- Run promotion and rollback verification with the deployed generation's own Python/runtime, retrying only transient Mission Control or LCD readiness failures.

TruePanel 1.2.0 RC1 graduates the hardened native lifecycle,
compatibility survey, Host ownership boundary, and clean-install path.

### Added

- Guarded install, uninstall, upgrade, repair, verify, rollback,
  cleanup, and promotion lifecycle contracts.
- Passive compatibility survey, storage classification, and
  privacy-safe support bundles.
- Dormant privileged Host Agent deployment with single-owner
  enforcement, readiness, fan-safety, acceptance, and cutover checks.
- Clean-install Run 3 regression and release evidence.

### Changed

- Fresh-install synchronization excludes source-local configuration,
  secrets, virtual environments, caches, history, and plugin state.
- Clean-install state can be quarantined outside the managed target.
- Support evidence is retained outside the managed installation root.
- Isolated TrueNAS virtual-environment bootstrap supports systems
  without `ensurepip`.
- Fresh buzzer defaults are safe and use the supported `pcspkr`
  backend while disabled.

### Validated

Clean-install Run 3 on the reference QNAP TVS-671 passed:

- genuine blank-target installation;
- first LCD hardware startup;
- Mission Control activation;
- automatic Flight Deck rotation;
- physical front-panel button navigation;
- controlled LCD-service restart;
- full TrueNAS reboot;
- native installed verification;
- motherboard fan control remaining Automatic;
- Host acceptance remaining PASS;
- standalone Host Agent remaining dormant and marker-gated.

Unsupported fresh-buzzer warnings fell from five pre-fix occurrences
to zero on corrected fresh startup, controlled restart, full reboot,
and final post-reboot physical validation.

## [1.1.0] - 2026-07-30

TruePanel 1.1.0 expands the platform with guarded cooling control,
thermal-policy observation, improved fan telemetry, startup effects,
and a complete visual documentation refresh.

### Cooling and fan control

- Added guarded manual fan profiles with command-socket isolation.
- Added automatic restoration, dead-man expiry, and safety recovery.
- Added configurable quiet, balanced, cooling boost, and Afterburners profiles.
- Added fan RPM, PWM, profile, authority, and safety-hold telemetry.
- Added calibrated fan gauges and corrected live dashboard rendering.
- Added fan-control history and recovery transition recording.
- Added simulation drills and calibration laboratory tools.
- Added persistent Fintek `f71882fg` driver loading for the TVS-671 reference deployment.

### Thermal policy

- Added observe-only thermal recommendations.
- Added recommendation history and alignment reporting.
- Added automatic-control readiness checks with explicit blockers.
- Added a deliberately unarmed automatic-control contract.
- Added dashboard visibility for thermal policy state and readiness.

### Flight Deck and hardware

- Added fan RPM, PWM, and safety status pages.
- Added red-to-green drive-bay startup animation.
- Improved LCD startup timing and graceful shutdown behavior.
- Fixed the QNAP LCD reader shutdown race.
- Improved fan inventory discovery and channel labeling.

### Mission Control

- Added guarded fan profile controls.
- Added cooling readiness and thermal policy panels.
- Added visible calibrated fan RPM gauges.
- Added operational fan-control history and safety state.

### Documentation and branding

- Added a new TruePanel logo.
- Added LCD Flight Deck renderings.
- Added Mission Control screenshots.
- Added an architecture diagram.
- Updated installation guidance for the TrueNAS POSTINIT deployment.
- Documented the Fintek driver, runtime paths, and production verification contract.

### Compatibility

The reference platform for 1.1.0 is:

- TrueNAS SCALE 25.10.5
- Python 3.11
- QNAP TVS-671
- A125 front-panel controller
- Fintek F71869A hardware monitor
- Six internal SATA drive bays
- Two verified chassis fan-control channels

Other QNAP systems remain unverified until their controller paths,
telemetry, and command maps are reproduced safely.

## [1.0.0]

- Added a hardened Mission Control web companion service with read-only defaults, guarded Night Mode persistence, LAN deployment controls, and operator CLI commands.

TruePanel 1.0.0 is the first stable release of the independent TruePanel platform.

### Flight Deck

- Production dashboard rotation with startup diagnostics, transitions, night mode, and idle behavior.
- Native character-ROM instruments, trends, progress indicators, and display-safe formatting.
- Centered server identity, network address, performance, storage, thermal, activity, and mission-status pages.
- Button-driven navigation through the A125 front-panel controller.

### Mission Control

- Priority-aware events, alert history, duplicate suppression, interruption policy, and recovery handling.
- Storage, SMART, thermal, pool, ZFS activity, and healthy-state watchers.
- Audible alert support and storage-specific alert rendering.
- Automatic routing of storage failures to the corresponding physical drive-bay indicator.

### Hardware platform

- Verified A125 communication on `/dev/ttyS1` at 1200 baud.
- Transaction ownership, response validation, timing evidence, and guarded laboratory access.
- TVS-671 enclosure inventory, storage topology, SMART telemetry, and command-center tooling.
- Verified six-bay identify LED control through `/dev/i2c-0` at SMBus address `0x33`.
- TrueNAS-safe systemd installation under `/opt/truepanel`.

### Platform services

- Plugin API v1 with isolation, administration commands, examples, and capability registration.
- Persistent historical telemetry and LCD history views.
- Theme packs, simulation scenarios, diagnostics, hardware inspection, and release-grade CLI commands.
- Project Stargate safety policy, authorization interlocks, evidence capture, protocol simulation, and reusable laboratory tooling.

### Repository and documentation

- Consolidated `main` and `develop` while preserving the complete project history.
- Removed generated artifacts, runtime state, stale backups, and obsolete root utilities.
- Added architecture, installation, hardware, CLI, Stargate, upgrade, contribution, security, and release documentation.
- Added a release contract that prevents prerelease version drift and missing release files.

### Compatibility

The reference platform for 1.0.0 is:

- TrueNAS SCALE 25.10
- Python 3.11
- QNAP TVS-671
- A125 front-panel controller
- Six internal SATA drive bays

Other compatible QNAP systems may work, but hardware writes must remain model-verified.

## Earlier milestones

The earlier `v0.7.0`, `v0.8.0-core`, `v0.9.0`, and `v1.0.0-rc0` tags preserve the development milestones that led to the stable platform.

### Fixed

- Primary LCD pages now rotate every five seconds, with a 120-second backlight timeout long enough to show a complete Flight Deck cycle.

- Persistent alert checks can no longer bypass normal menu advancement and stall the LCD on one page.

- Mission Control, Event Queue, and Alert History diagnostic views no longer occupy the primary LCD rotation; a persistent incident interrupts once and then returns immediately to normal Flight Deck pages.

- Left and right hardware buttons now always escape Event Queue and Alert History pages instead of redrawing a single entry indefinitely.

- Alert interruptions are latched per incident, preventing transient healthy samples or alternating warnings from repeatedly taking over Flight Deck.

- Persistent unchanged alerts interrupt once, then remain visible through normal Flight Deck status, SMART, queue, and history rotation.
