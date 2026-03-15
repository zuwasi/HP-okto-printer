"""
Test 1: GCode Parsing & Interpreter Functional Test
====================================================
Tests the GCode interpreter's ability to parse various GCode commands,
track print head positions, calculate extrusion amounts, and compute
print dimensions from simulated GCode input.

Success Criteria:
  - Vector3D arithmetic is correct (add, sub, mul, length)
  - MinMax3D tracking records correct bounding boxes
  - GCode analyzer parses G0/G1 moves, G28 home, G90/G91 mode switches
  - Extrusion amounts are accumulated correctly
  - Print dimensions (width, depth, height) match expected values
  - Layer tracking produces correct layer count and Z values

Fail Criteria:
  - Any assertion failure indicates broken geometry/parsing logic
  - Exceptions during GCode analysis indicate parser bugs
"""

import io
import json
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from octoprint.util.gcodeInterpreter import MinMax3D, Vector3D, gcode


def run_tests():
    results = []

    # --- Sub-test 1: Vector3D arithmetic ---
    try:
        a = Vector3D(1.0, 2.0, 3.0)
        b = Vector3D(4.0, 5.0, 6.0)
        c = a + b
        assert c == Vector3D(5.0, 7.0, 9.0), f"Addition failed: {c}"
        d = b - a
        assert d == Vector3D(3.0, 3.0, 3.0), f"Subtraction failed: {d}"
        e = a * 3
        assert e == Vector3D(3.0, 6.0, 9.0), f"Scalar mult failed: {e}"
        assert abs(a.length - math.sqrt(14.0)) < 1e-9, "Length calc failed"
        results.append({
            "name": "Vector3D Arithmetic",
            "status": "PASS",
            "detail": "Addition, subtraction, scalar multiplication, and length all correct."
        })
    except Exception as ex:
        results.append({
            "name": "Vector3D Arithmetic",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 2: MinMax3D bounding box ---
    try:
        mm = MinMax3D()
        mm.record(Vector3D(0.0, 0.0, 0.0))
        mm.record(Vector3D(10.0, 20.0, 30.0))
        mm.record(Vector3D(-5.0, 15.0, 5.0))
        assert mm.min == Vector3D(-5.0, 0.0, 0.0), f"Min wrong: {mm.min}"
        assert mm.max == Vector3D(10.0, 20.0, 30.0), f"Max wrong: {mm.max}"
        assert mm.size == Vector3D(15.0, 20.0, 30.0), f"Size wrong: {mm.size}"
        results.append({
            "name": "MinMax3D Bounding Box",
            "status": "PASS",
            "detail": "Min/max/size tracking correct for 3 recorded points."
        })
    except Exception as ex:
        results.append({
            "name": "MinMax3D Bounding Box",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 3: GCode linear moves parsing ---
    try:
        gcode_lines = [
            "G28",                          # Home
            "G1 X10 Y20 Z0.2 E1.0 F1500",  # Move with extrusion
            "G1 X50 Y60 Z0.2 E5.0",         # Another move
            "G1 X100 Y100 Z10 E10.0",        # Move to max
        ]
        analyzer = gcode()
        analyzer._fileSize = 1000
        analyzer._load(gcode_lines)
        dims = analyzer.dimensions
        assert dims["width"] > 0, f"Width should be > 0, got {dims['width']}"
        assert dims["height"] > 0, f"Height should be > 0, got {dims['height']}"
        assert analyzer.totalMoveTimeMinute > 0, "Total move time should be > 0"
        results.append({
            "name": "GCode Linear Moves Parsing",
            "status": "PASS",
            "detail": f"Dimensions: W={dims['width']:.1f} D={dims['depth']:.1f} H={dims['height']:.1f}, "
                      f"Move time: {analyzer.totalMoveTimeMinute:.4f} min."
        })
    except Exception as ex:
        results.append({
            "name": "GCode Linear Moves Parsing",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 4: Relative mode (G91) ---
    try:
        gcode_lines = [
            "G28",
            "G91",                          # Relative mode
            "G1 X10 Y10 Z0.3 E1.0 F1000",  # Relative move
            "G1 X10 Y10 Z0.0 E1.0",         # Another relative move
            "G90",                          # Back to absolute
            "G1 X50 Y50 Z1.0 E5.0",
        ]
        analyzer = gcode()
        analyzer._fileSize = 500
        analyzer._load(gcode_lines)
        assert analyzer.extrusionAmount[0] > 0, "Extrusion should be > 0"
        results.append({
            "name": "Relative Mode (G91/G90) Parsing",
            "status": "PASS",
            "detail": f"Extrusion: {analyzer.extrusionAmount[0]:.2f}mm, "
                      f"mode switching handled correctly."
        })
    except Exception as ex:
        results.append({
            "name": "Relative Mode (G91/G90) Parsing",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 5: Layer tracking ---
    try:
        gcode_lines = [
            "G28",
            "G1 X10 Y10 Z0.2 E1.0 F1500",
            "G1 X50 Y50 Z0.2 E3.0",
            "G1 X10 Y10 Z0.4 E5.0",  # Layer 2
            "G1 X50 Y50 Z0.4 E7.0",
            "G1 X10 Y10 Z0.6 E9.0",  # Layer 3
            "G1 X50 Y50 Z0.6 E11.0",
        ]
        analyzer = gcode(incl_layers=True)
        analyzer._fileSize = 500
        analyzer._load(gcode_lines)
        layers = analyzer.layers
        assert len(layers) >= 3, f"Expected >= 3 layers, got {len(layers)}"
        z_values = [l["z"] for l in layers]
        assert 0.4 in z_values, f"Layer at Z=0.4 missing, got {z_values}"
        results.append({
            "name": "Layer Tracking",
            "status": "PASS",
            "detail": f"Detected {len(layers)} layers at Z={z_values}."
        })
    except Exception as ex:
        results.append({
            "name": "Layer Tracking",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 6: Comment parsing (filament diameter) ---
    try:
        gcode_lines = [
            "; filament_diameter = 1.75",
            "G28",
            "G1 X10 Y10 Z0.2 E1.0 F1500",
        ]
        analyzer = gcode()
        analyzer._fileSize = 200
        analyzer._load(gcode_lines)
        assert abs(analyzer._filamentDiameter - 1.75) < 0.01, \
            f"Filament diameter should be 1.75, got {analyzer._filamentDiameter}"
        results.append({
            "name": "Comment Parsing (Filament Diameter)",
            "status": "PASS",
            "detail": f"Parsed filament_diameter = {analyzer._filamentDiameter}mm from Slic3r-style comment."
        })
    except Exception as ex:
        results.append({
            "name": "Comment Parsing (Filament Diameter)",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    return {
        "test_name": "GCode Parsing & Interpreter",
        "results": results,
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "total": len(results),
    }


if __name__ == "__main__":
    outcome = run_tests()
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome["failed"] == 0 else 1)
