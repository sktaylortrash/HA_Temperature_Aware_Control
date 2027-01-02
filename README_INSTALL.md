# Temperature-Aware Control: shared verification engine development overlay

This is an overlay, **not a complete repository**. Preserve every existing file not included in this archive. This update replaces `__init__.py`, `cycle.py`, `sensor.py`, and `select.py` and adds `retry_engine.py`, `verification_diagnostic.py` and tests.

## Install with GitHub Desktop

1. Ensure the existing working version is committed and pushed.
2. Extract this ZIP into the root of your local HA_Temperature_Aware_Control repository, merging the `custom_components` folder.
3. Review the diff in GitHub Desktop. Do not delete other files, including `hacs.json`.
4. Commit and push, validate GitHub Actions, then update the integration and restart Home Assistant.
5. Use the disconnected spare plug. Check all controller entities and logs before running diagnostics.

## Run diagnostic

In **Tools -> Actions**, use `temperature_aware_control.run_verification_diagnostic` with:

```yaml
entry_id: YOUR_TAC_PLUG_TEST_CONFIG_ENTRY_ID
scenario: on_failure
```

Scenarios: `on_failure`, `off_failure`, `both_failures`, `on_retry_success`, `off_retry_success`.

Entry ID is the HA config entry ID, not the entity ID. The controller must be idle, in automatic override mode, without an active deadline or fault, and the physical switch must report `off`. No switch commands are sent by the simulated executor. The diagnostic does not persist across restarts. A scheduled evaluation that occurs while the diagnostic is active is skipped; normal scheduling resumes on its next tick. Diagnostic results are in the new status/result sensors. Failure notifications use a separate `[TEST]` identifier.

## Test locally

From a working directory **outside** the repository folder (to avoid the existing `select.py` shadowing Python's standard-library `select` module):

```sh
cd /tmp
python -m unittest discover -s /path/to/repository/tests -v
```

## Scope and caveats

- The production retry engine is now shared with the simulated executor, with bounded attempts and retry intervals.
- The diagnostic is a dry-run; it validates retry decisions and notification paths, not actual physical switch failure behavior.
- This package was syntax checked and nine isolated tests passed. It has **not** been tested inside your Home Assistant runtime or against the full repository test suite.
- No actual switch commands are issued by diagnostics. Existing scheduled cycle and override code still operates the real switch in normal mode.
- This build does not add a diagnostic select entity or persist test results across a restart.
- To roll back, revert the Git commit and redeploy the previous working version; merely reverting Git without reinstalling does not revert Home Assistant's installed files.

## Configuration unload safety update

Before unloading entities, the controller now requests switch OFF and verifies it using the shared retry engine. If OFF verification fails, unload is rejected and a fault notification is generated. Successful unload retains the absolute persisted cycle/override deadline, so the next setup can reconcile it without extending the cycle. This intentionally causes a brief OFF interruption during an active cycle configuration reload; an unexpired cycle may turn back ON after successful reload. A full Home Assistant restart is different: Home Assistant cannot run the unload callback when abruptly powered off, so physical switch power behavior is device-dependent.

This is a fail-closed policy for a normal integration unload, **not a guarantee of physical safety on crash or power loss**. Do not connect actual heating equipment until runtime testing confirms the behavior.

## Restart interruption diagnostic

New scenario: `restart_interruption`. Start only when the controller is idle, automatic, no active cycle deadline, fault OK, and the spare switch off. The diagnostic writes a small per-controller marker, enters `waiting_for_restart`, and waits for 120 seconds. It does not command the switch. Scheduled evaluations are suppressed while the diagnostic is active. Restart Home Assistant while the diagnostic status says `waiting_for_restart` and before the 120 seconds expire.

```yaml
action: temperature_aware_control.run_verification_diagnostic
data:
  entry_id: 01MB9NMX1APFQ06WBXERAZE1YC
  scenario: restart_interruption
```

After restart, the marker is consumed and removed; no diagnostic session is restored. Diagnostic status reports `passed` only if the controller is idle, in automatic mode, and has no active deadline at the time of marker recovery. Otherwise it reports `failed`. A `[TEST]` persistent notification reports the result. This does not suppress the integration's normal startup evaluation; a subsequent legitimate cycle may begin after startup delay. If you do not restart within 120 seconds, the scenario expires and clears its marker.

**Limitations:** This tests recovery of diagnostic state, not a guarantee that all physical switch operations are prevented during a Home Assistant restart. A restart can invoke the integration's normal unload safety OFF command; the diagnostic itself does not issue one. Keep equipment disconnected.

## P0 production safety hardening (development build)

- On startup with no persisted active cycle, an ON, unknown, or unavailable switch is commanded OFF and verified before the controller becomes idle.
- Shutdown intent (`shutdown_pending`) and retry count are persisted with existing cycle/override state. On exhausted OFF verification, controller enters `fault`, blocks new cycles/override changes, and schedules retry after 60, 120, 240 then 300 seconds (capped).
- A subsequent verified OFF clears pending intent and reports recovery. Startup prioritizes any pending OFF requirement over cycle resumption.
- This does not guarantee OFF when the device is physically unreachable, nor during power loss. Do not connect real equipment until verified in Home Assistant.

### Runtime validation order
1. Keep spare plug disconnected; restart and confirm both controllers load, no new logs, status idle, fault OK, switch off.
2. With no active cycle, manually turn the spare plug ON and restart Home Assistant; after startup reconciliation it should turn OFF. This is a real switch command test.
3. Run one normal 1-minute cycle; confirm OFF and cleared deadline.
4. Do not deliberately make the multi-interface device unavailable. Persistent retry recovery is not yet validated against a real failure.

This is a source overlay, not a full repository. Preserve unrelated files. The added P0 contract checks are static; 14 total tests passed but hardware failure handling still requires runtime verification.

## Change controlled switch in Options

After installing this overlay and restarting Home Assistant, go to Settings -> Devices & services -> Temperature-Aware Control -> TAC Plug Test -> Configure. The options flow now includes a **Controlled switch** step after Schedule and before Reliability.

Safety rules for changing the switch:
- Controller must be idle, with no cycle deadline, automatic override, no pending shutdown fault, and no active diagnostic.
- Both the currently configured switch and the proposed replacement must report Off.
- A replacement already assigned to another TAC execution controller is rejected.
- Saving causes the existing integration to unload and verify the old switch Off before the new switch is used. If OFF verification fails, unload is rejected.
- Other settings and persisted cycle/override state remain intact. No switch change is allowed while a cycle is active.

Keep both switches disconnected from equipment during reassignment and testing. Verify the old switch stays Off and the new switch completes a one-minute cycle. This is a development overlay; Home Assistant runtime validation is still required.

## TAC-060: Persistent fault tracking

This update extends the existing controller Store record with `fault` and `last_resolved_fault`. It preserves cycle deadlines, overrides, shutdown_pending and retry counts. An older record with shutdown_pending but no fault is migrated to a shutdown_verification_failed record. An unresolved fault takes priority during startup reconciliation and must be verified OFF before it is cleared.

New read-only sensors: Active fault type, Fault since, Last fault attempt, Fault attempts, Last resolved fault, Last fault resolution. These are per-controller and event-driven. Timestamp sensors are stored as ISO datetimes.

The current scope records activation and shutdown verification faults; TAC-061 will add availability monitoring. This is not a new failure-injection scenario. Do not disconnect the standalone plug solely to test persistence; first verify entities and normal cycle behavior. Restart persistence of a live fault has not yet been validated in Home Assistant.

Validation: 20 isolated and structural tests passed; syntax and ZIP checks passed. These are not full Home Assistant integration tests.

## TAC-060 fault-persistence diagnostic

New scenario: `fault_persistence`. This uses a **separate diagnostic marker field in the same per-controller Store record** as the real fault data. It does NOT set the production fault, issue switch commands, or interfere with the physical switch. It tests that a fault-shaped record with an original timestamp survives a restart and is then cleared.

Requirements: controller idle, no active cycle, automatic override, real fault absent, shutdown_pending false, switch reports Off, and no active diagnostic.

In Tools -> Actions:

```yaml
action: temperature_aware_control.run_verification_diagnostic
data:
  entry_id: 01MB9NMX1APFQ06WBXERAZE1YC
  scenario: fault_persistence
```

Verify Diagnostic Status `waiting_for_restart`, then restart Home Assistant within **120 seconds**. After restart, Diagnostic Status should be `passed`, Diagnostic Result `fault_persistence: timestamp_preserved; attempts=0`, and a `[TEST] TAC fault persistence recovery` notification should include the original timestamp. The marker is cleared. Active Fault Type remains `none`, since this is NOT a real equipment fault. If no restart occurs within 120 seconds, it expires and clears the marker.

This does **not** prove that a real unresolved hardware fault survives a restart, nor that Home Assistant can safely unload an unavailable switch. Those require separate controlled integration tests. Keep equipment disconnected. 23 isolated/structural tests passed, but Home Assistant runtime validation is pending.
