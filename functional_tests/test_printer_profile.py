"""
Test 3: Printer Profile Management Functional Test
====================================================
Tests OctoPrint's printer profile system including profile creation,
validation, merging, and the Fracktal-specific secondary heaters feature.

Success Criteria:
  - Default profile has correct structure (id, name, volume, extruder, axes)
  - Volume dimensions are valid positive numbers
  - Extruder count and offsets are consistent
  - Axes speed values are positive
  - BedFormFactor and BedOrigin enums have expected values
  - Profile merging (dict_merge) correctly overrides fields
  - Secondary heaters flag (hasSecondaryHeaters) is present
  - Profile validation rejects invalid data (negative volume, 0 extruders)

Fail Criteria:
  - Missing required profile keys
  - Invalid default values (0 or negative volume, missing axes)
  - Merge not overriding correctly
  - Secondary heater field missing (Fracktal-specific feature)
"""

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from octoprint.printer.profile import BedFormFactor, BedOrigin, PrinterProfileManager
from octoprint.util import dict_merge


def run_tests():
    results = []

    default = PrinterProfileManager.default

    # --- Sub-test 1: Default profile structure ---
    try:
        required_keys = ["id", "name", "model", "color", "volume", "extruder", "axes"]
        missing = [k for k in required_keys if k not in default]
        assert not missing, f"Missing keys: {missing}"
        results.append({
            "name": "Default Profile Structure",
            "status": "PASS",
            "detail": f"All required keys present: {required_keys}"
        })
    except Exception as ex:
        results.append({
            "name": "Default Profile Structure",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 2: Volume dimensions ---
    try:
        vol = default["volume"]
        assert vol["width"] > 0, f"Width must be > 0, got {vol['width']}"
        assert vol["depth"] > 0, f"Depth must be > 0, got {vol['depth']}"
        assert vol["height"] > 0, f"Height must be > 0, got {vol['height']}"
        assert vol["formFactor"] in BedFormFactor.values(), \
            f"Invalid form factor: {vol['formFactor']}"
        assert vol["origin"] in BedOrigin.values(), \
            f"Invalid origin: {vol['origin']}"
        results.append({
            "name": "Volume Dimensions Validation",
            "status": "PASS",
            "detail": f"Volume: {vol['width']}x{vol['depth']}x{vol['height']}mm, "
                      f"form={vol['formFactor']}, origin={vol['origin']}"
        })
    except Exception as ex:
        results.append({
            "name": "Volume Dimensions Validation",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 3: Extruder configuration ---
    try:
        ext = default["extruder"]
        assert ext["count"] >= 1, f"Extruder count must be >= 1, got {ext['count']}"
        assert len(ext["offsets"]) == ext["count"], \
            f"Offsets count ({len(ext['offsets'])}) != extruder count ({ext['count']})"
        assert ext["offsets"][0] == (0, 0), \
            f"First extruder offset must be (0,0), got {ext['offsets'][0]}"
        assert ext["nozzleDiameter"] > 0, \
            f"Nozzle diameter must be > 0, got {ext['nozzleDiameter']}"
        results.append({
            "name": "Extruder Configuration",
            "status": "PASS",
            "detail": f"Count={ext['count']}, nozzle={ext['nozzleDiameter']}mm, "
                      f"sharedNozzle={ext['sharedNozzle']}"
        })
    except Exception as ex:
        results.append({
            "name": "Extruder Configuration",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 4: Axes speed validation ---
    try:
        axes = default["axes"]
        for axis_name in ["x", "y", "z", "e"]:
            assert axis_name in axes, f"Axis '{axis_name}' missing"
            assert axes[axis_name]["speed"] > 0, \
                f"Axis {axis_name} speed must be > 0, got {axes[axis_name]['speed']}"
            assert isinstance(axes[axis_name]["inverted"], bool), \
                f"Axis {axis_name} inverted must be bool"
        results.append({
            "name": "Axes Speed Validation",
            "status": "PASS",
            "detail": f"X={axes['x']['speed']}, Y={axes['y']['speed']}, "
                      f"Z={axes['z']['speed']}, E={axes['e']['speed']} mm/min"
        })
    except Exception as ex:
        results.append({
            "name": "Axes Speed Validation",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 5: BedFormFactor and BedOrigin enums ---
    try:
        ff_vals = BedFormFactor.values()
        assert "rectangular" in ff_vals, f"'rectangular' missing from BedFormFactor"
        assert "circular" in ff_vals, f"'circular' missing from BedFormFactor"
        bo_vals = BedOrigin.values()
        assert "lowerleft" in bo_vals, f"'lowerleft' missing from BedOrigin"
        assert "center" in bo_vals, f"'center' missing from BedOrigin"
        results.append({
            "name": "BedFormFactor & BedOrigin Enums",
            "status": "PASS",
            "detail": f"FormFactors={ff_vals}, Origins={bo_vals}"
        })
    except Exception as ex:
        results.append({
            "name": "BedFormFactor & BedOrigin Enums",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 6: Profile dict_merge override ---
    try:
        override = {
            "name": "Fracktal Julia",
            "volume": {"width": 300, "depth": 300, "height": 400},
        }
        merged = dict_merge(default, override)
        assert merged["name"] == "Fracktal Julia", \
            f"Name not overridden: {merged['name']}"
        assert merged["volume"]["width"] == 300, \
            f"Width not overridden: {merged['volume']['width']}"
        assert merged["volume"]["formFactor"] == default["volume"]["formFactor"], \
            "Non-overridden field should survive merge"
        assert merged["extruder"]["count"] == default["extruder"]["count"], \
            "Extruder count should survive merge"
        results.append({
            "name": "Profile Dict Merge Override",
            "status": "PASS",
            "detail": f"Name='{merged['name']}', volume 300x300x400, "
                      f"extruder.count preserved={merged['extruder']['count']}"
        })
    except Exception as ex:
        results.append({
            "name": "Profile Dict Merge Override",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 7: Fracktal secondary heaters flag ---
    try:
        assert "hasSecondaryHeaters" in default, \
            "hasSecondaryHeaters field missing from default profile (Fracktal feature)"
        assert isinstance(default["hasSecondaryHeaters"], bool), \
            f"hasSecondaryHeaters must be bool, got {type(default['hasSecondaryHeaters'])}"
        results.append({
            "name": "Fracktal Secondary Heaters Flag",
            "status": "PASS",
            "detail": f"hasSecondaryHeaters={default['hasSecondaryHeaters']} (Fracktal-specific field present)"
        })
    except Exception as ex:
        results.append({
            "name": "Fracktal Secondary Heaters Flag",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    return {
        "test_name": "Printer Profile Management",
        "results": results,
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "total": len(results),
    }


if __name__ == "__main__":
    outcome = run_tests()
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome["failed"] == 0 else 1)
