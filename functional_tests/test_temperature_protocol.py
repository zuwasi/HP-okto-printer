"""
Test 2: Temperature Parsing & Serial Protocol Functional Test
==============================================================
Tests OctoPrint's serial communication regex patterns for parsing
firmware temperature reports, position reports, SD card status, and
GCode command identification from simulated serial responses.

Success Criteria:
  - Temperature regex correctly parses T: (hotend), B: (bed), H: (secondary heater) reports
  - Target and actual temps are extracted accurately
  - Multi-tool temperature lines are parsed (T0, T1, etc.)
  - Position report regex extracts X/Y/Z/E coordinates
  - SD printing byte progress regex works
  - GCode command regex identifies G/M/T commands
  - Marlin kill-error regex detects fatal errors

Fail Criteria:
  - Regex match failures on valid firmware output strings
  - Incorrect numeric extraction from temperature/position strings
  - Missing tool identification in multi-extruder reports
"""

import json
import os
import re
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from octoprint.util.comm import (
    regex_command,
    regex_marlinKillError,
    regex_position,
    regex_sdPrintingByte,
    regex_temp,
)


def run_tests():
    results = []

    # --- Sub-test 1: Single hotend temperature ---
    try:
        line = "ok T:210.5 /215.0 B:60.2 /60.0"
        matches = list(regex_temp.finditer(line))
        t_match = [m for m in matches if m.group("tool") == "T"]
        b_match = [m for m in matches if m.group("tool") == "B"]
        assert len(t_match) == 1, f"Expected 1 T match, got {len(t_match)}"
        assert abs(float(t_match[0].group("actual")) - 210.5) < 0.01
        assert abs(float(t_match[0].group("target")) - 215.0) < 0.01
        assert len(b_match) == 1, f"Expected 1 B match, got {len(b_match)}"
        assert abs(float(b_match[0].group("actual")) - 60.2) < 0.01
        results.append({
            "name": "Single Hotend Temp Parse",
            "status": "PASS",
            "detail": "T:210.5/215.0, B:60.2/60.0 parsed correctly."
        })
    except Exception as ex:
        results.append({
            "name": "Single Hotend Temp Parse",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 2: Multi-extruder temperatures ---
    try:
        line = "ok T0:200.0 /200.0 T1:195.5 /200.0 B:55.0 /60.0"
        matches = list(regex_temp.finditer(line))
        tool_ids = [m.group("tool") for m in matches]
        assert "T0" in tool_ids, f"T0 not found in {tool_ids}"
        assert "T1" in tool_ids, f"T1 not found in {tool_ids}"
        assert "B" in tool_ids, f"B not found in {tool_ids}"
        t1 = [m for m in matches if m.group("tool") == "T1"][0]
        assert abs(float(t1.group("actual")) - 195.5) < 0.01
        results.append({
            "name": "Multi-Extruder Temp Parse",
            "status": "PASS",
            "detail": f"Tools detected: {tool_ids}, T1 actual=195.5 correct."
        })
    except Exception as ex:
        results.append({
            "name": "Multi-Extruder Temp Parse",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 3: Secondary heater (H0, H1) parsing ---
    try:
        line = "ok T:210.0 /210.0 B:60.0 /60.0 H0:45.0 /50.0 H1:42.5 /50.0"
        matches = list(regex_temp.finditer(line))
        h_matches = [m for m in matches if m.group("tool").startswith("H")]
        assert len(h_matches) >= 2, f"Expected >= 2 H matches, got {len(h_matches)}"
        h0 = [m for m in matches if m.group("tool") == "H0"][0]
        assert abs(float(h0.group("actual")) - 45.0) < 0.01
        assert abs(float(h0.group("target")) - 50.0) < 0.01
        results.append({
            "name": "Secondary Heater (H0/H1) Parse",
            "status": "PASS",
            "detail": f"H0: actual=45.0, target=50.0; H1 detected. Fracktal secondary heaters OK."
        })
    except Exception as ex:
        results.append({
            "name": "Secondary Heater (H0/H1) Parse",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 4: Position report parsing ---
    try:
        line = "X:125.00 Y:100.00 Z:10.50 E:250.00"
        match = regex_position.search(line)
        assert match is not None, "Position regex did not match"
        assert abs(float(match.group("x")) - 125.0) < 0.01
        assert abs(float(match.group("y")) - 100.0) < 0.01
        assert abs(float(match.group("z")) - 10.5) < 0.01
        assert abs(float(match.group("e")) - 250.0) < 0.01
        results.append({
            "name": "Position Report Parse",
            "status": "PASS",
            "detail": "X:125.00 Y:100.00 Z:10.50 E:250.00 parsed correctly."
        })
    except Exception as ex:
        results.append({
            "name": "Position Report Parse",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 5: SD printing byte progress ---
    try:
        line = "SD printing byte 1234/5678"
        match = regex_sdPrintingByte.search(line)
        assert match is not None, "SD printing regex did not match"
        assert int(match.group("current")) == 1234
        assert int(match.group("total")) == 5678
        results.append({
            "name": "SD Printing Progress Parse",
            "status": "PASS",
            "detail": "1234/5678 progress parsed correctly."
        })
    except Exception as ex:
        results.append({
            "name": "SD Printing Progress Parse",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 6: GCode command identification ---
    try:
        test_cases = [
            ("G28", "G28"),
            ("G1 X10 Y20 Z0.2 E1.0", "G1"),
            ("M104 S200", "M104"),
            ("T1", None),  # T commands use codeT group
        ]
        all_ok = True
        details = []
        for cmd_line, expected_gm in test_cases:
            match = regex_command.search(cmd_line)
            assert match is not None, f"No match for '{cmd_line}'"
            got = match.group("codeGM")
            if expected_gm is not None:
                assert got == expected_gm, f"For '{cmd_line}': expected {expected_gm}, got {got}"
            details.append(f"'{cmd_line}' -> GM={got}, T={match.group('codeT')}")
        results.append({
            "name": "GCode Command Identification",
            "status": "PASS",
            "detail": "; ".join(details)
        })
    except Exception as ex:
        results.append({
            "name": "GCode Command Identification",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 7: Marlin kill error detection ---
    try:
        error_lines = [
            "Heating failed",
            "Thermal Runaway",
            "MAXTEMP triggered",
            "MINTEMP triggered",
            "Watchdog barked",
        ]
        safe_lines = [
            "ok T:200.0 /200.0",
            "echo: printing",
        ]
        for err in error_lines:
            assert regex_marlinKillError.search(err), f"Should match: '{err}'"
        for safe in safe_lines:
            assert not regex_marlinKillError.search(safe), f"Should NOT match: '{safe}'"
        results.append({
            "name": "Marlin Kill Error Detection",
            "status": "PASS",
            "detail": f"Correctly detected {len(error_lines)} kill errors, "
                      f"correctly ignored {len(safe_lines)} safe lines."
        })
    except Exception as ex:
        results.append({
            "name": "Marlin Kill Error Detection",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    return {
        "test_name": "Temperature & Serial Protocol Parsing",
        "results": results,
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "total": len(results),
    }


if __name__ == "__main__":
    outcome = run_tests()
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome["failed"] == 0 else 1)
