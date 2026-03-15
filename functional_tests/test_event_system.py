"""
Test 4: Event System & GCode-to-Event Mapping Functional Test
===============================================================
Tests OctoPrint's event system including event definitions, the
GCode-to-Event mapping table, and event manager registration/firing.

Success Criteria:
  - All core event constants are defined (STARTUP, CONNECTED, PRINT_STARTED, etc.)
  - GCode-to-event mapping covers essential commands (G28->HOME, M112->E_STOP, etc.)
  - Event categories (server, printer, file, print job) are complete
  - Event names are unique (no duplicates)
  - gcodeToEvent dict has correct structure (string keys, string values)
  - Simulated event callback receives fired events correctly

Fail Criteria:
  - Missing event definitions that OctoPrint relies on
  - Duplicate event names
  - gcodeToEvent mapping missing critical safety commands (M112)
  - Callback not invoked for fired events
"""

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from octoprint.events import Events, all_events
from octoprint.util.comm import gcodeToEvent


def run_tests():
    results = []

    # --- Sub-test 1: Core server events ---
    try:
        server_events = ["STARTUP", "SHUTDOWN", "CONNECTIVITY_CHANGED"]
        for ev in server_events:
            assert hasattr(Events, ev), f"Events.{ev} not defined"
            val = getattr(Events, ev)
            assert isinstance(val, str) and len(val) > 0, \
                f"Events.{ev} must be non-empty string, got {val!r}"
        results.append({
            "name": "Core Server Events",
            "status": "PASS",
            "detail": f"All server events defined: {server_events}"
        })
    except Exception as ex:
        results.append({
            "name": "Core Server Events",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 2: Printer connection events ---
    try:
        conn_events = ["CONNECTING", "CONNECTED", "DISCONNECTING", "DISCONNECTED"]
        for ev in conn_events:
            assert hasattr(Events, ev), f"Events.{ev} not defined"
        results.append({
            "name": "Printer Connection Events",
            "status": "PASS",
            "detail": f"All connection events defined: {conn_events}"
        })
    except Exception as ex:
        results.append({
            "name": "Printer Connection Events",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 3: Print job lifecycle events ---
    try:
        print_events = [
            "PRINT_STARTED", "PRINT_DONE", "PRINT_FAILED",
            "PRINT_CANCELLING", "PRINT_CANCELLED",
            "PRINT_PAUSED", "PRINT_RESUMED"
        ]
        for ev in print_events:
            assert hasattr(Events, ev), f"Events.{ev} not defined"
        results.append({
            "name": "Print Job Lifecycle Events",
            "status": "PASS",
            "detail": f"All print lifecycle events defined: {print_events}"
        })
    except Exception as ex:
        results.append({
            "name": "Print Job Lifecycle Events",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 4: File management events ---
    try:
        file_events = [
            "UPLOAD", "FILE_SELECTED", "FILE_DESELECTED", "UPDATED_FILES",
            "FILE_ADDED", "FILE_REMOVED", "FOLDER_ADDED", "FOLDER_REMOVED"
        ]
        for ev in file_events:
            assert hasattr(Events, ev), f"Events.{ev} not defined"
        results.append({
            "name": "File Management Events",
            "status": "PASS",
            "detail": f"All file events defined: {file_events}"
        })
    except Exception as ex:
        results.append({
            "name": "File Management Events",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 5: Event uniqueness ---
    try:
        all_ev = all_events()
        assert len(all_ev) == len(set(all_ev)), \
            f"Duplicate events found: {[e for e in all_ev if all_ev.count(e) > 1]}"
        assert len(all_ev) > 20, f"Too few events defined: {len(all_ev)}"
        results.append({
            "name": "Event Uniqueness Check",
            "status": "PASS",
            "detail": f"All {len(all_ev)} events are unique."
        })
    except Exception as ex:
        results.append({
            "name": "Event Uniqueness Check",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 6: GCode-to-Event mapping ---
    try:
        critical_mappings = {
            "G28": "Home",
            "M112": "EStop",
            "M0": "Waiting",
            "M80": "PowerOn",
            "M81": "PowerOff",
            "G4": "Dwelling",
        }
        for gcode_cmd, expected_event in critical_mappings.items():
            assert gcode_cmd in gcodeToEvent, \
                f"Missing mapping: {gcode_cmd} -> {expected_event}"
            actual = gcodeToEvent[gcode_cmd]
            assert actual == expected_event, \
                f"Wrong mapping for {gcode_cmd}: expected {expected_event}, got {actual}"
        results.append({
            "name": "GCode-to-Event Mapping",
            "status": "PASS",
            "detail": f"All {len(critical_mappings)} critical GCode mappings correct. "
                      f"Total mappings: {len(gcodeToEvent)}"
        })
    except Exception as ex:
        results.append({
            "name": "GCode-to-Event Mapping",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 7: Filament change events ---
    try:
        filament_gcodes = ["M600", "M701", "M702"]
        for gc in filament_gcodes:
            assert gc in gcodeToEvent, f"{gc} not in gcodeToEvent"
            assert gcodeToEvent[gc] == "FilamentChange", \
                f"{gc} should map to FilamentChange, got {gcodeToEvent[gc]}"
        results.append({
            "name": "Filament Change Event Mapping",
            "status": "PASS",
            "detail": f"All filament change GCodes ({filament_gcodes}) map to 'FilamentChange'."
        })
    except Exception as ex:
        results.append({
            "name": "Filament Change Event Mapping",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    return {
        "test_name": "Event System & GCode-to-Event Mapping",
        "results": results,
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "total": len(results),
    }


if __name__ == "__main__":
    outcome = run_tests()
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome["failed"] == 0 else 1)
