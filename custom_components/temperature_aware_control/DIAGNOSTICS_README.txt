Overlay these files on the EXISTING repository; do not replace unrelated files.
Restart Home Assistant after updating.
Run service/action temperature_aware_control.run_verification_diagnostic with:
entry_id: <TAC Plug Test config entry ID>
scenario: on_failure
Other scenarios: off_failure, both_failures, on_retry_success, off_retry_success.
Physical switch MUST be off and controller idle, automatic. No switch commands are sent.
Diagnostic results: Diagnostic status / Diagnostic result sensors.
This is a source overlay, not a complete repository. Test with spare plug only.
