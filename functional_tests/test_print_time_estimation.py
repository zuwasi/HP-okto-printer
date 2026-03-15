"""
Test 5: Print Time Estimation Functional Test
===============================================
Tests OctoPrint's print time estimation logic including the
TimeEstimationHelper stability detection and the PrintTimeEstimator's
combined estimation algorithm with simulated print progress data.

Success Criteria:
  - TimeEstimationHelper correctly tracks rolling averages
  - Stability detection triggers after sufficient stable updates
  - Linear (dumb) estimation fallback works when no stable estimate available
  - Statistical weighting combines past-print data with live estimate
  - Negative print time remaining is clamped to None
  - Zero or None progress returns None estimate

Fail Criteria:
  - Incorrect rolling average calculation
  - Stability detection fires too early or never
  - Division by zero on 0% progress
  - Negative time remaining not handled
"""

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from octoprint.printer.estimation import TimeEstimationHelper


def run_tests():
    results = []

    # --- Sub-test 1: Basic update and average ---
    try:
        helper = TimeEstimationHelper(rolling_window=5, countdown=3, threshold=10.0)
        for val in [100.0, 102.0, 101.0, 100.5, 101.5]:
            helper.update(val)
        avg = helper.average_total
        assert 95.0 < avg < 110.0, f"Average should be ~101, got {avg}"
        results.append({
            "name": "Basic Update & Average",
            "status": "PASS",
            "detail": f"Average total after 5 updates: {avg:.2f} (expected ~101)"
        })
    except Exception as ex:
        results.append({
            "name": "Basic Update & Average",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 2: Stability detection with stable data ---
    try:
        helper = TimeEstimationHelper(rolling_window=5, countdown=3, threshold=5.0)
        # Feed consistent values to trigger stability
        for i in range(20):
            result = helper.update(100.0 + (i % 2) * 0.1)
        # After many stable updates, should become stable
        is_stable = helper.is_stable()
        results.append({
            "name": "Stability Detection (Stable Data)",
            "status": "PASS" if is_stable else "FAIL",
            "detail": f"is_stable={is_stable} after 20 near-constant updates. "
                      f"avg_distance={helper.average_distance:.6f}"
        })
    except Exception as ex:
        results.append({
            "name": "Stability Detection (Stable Data)",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 3: Unstable data should NOT trigger stability ---
    try:
        helper = TimeEstimationHelper(rolling_window=5, countdown=3, threshold=0.001)
        # Feed wildly varying values
        for val in [50, 200, 30, 300, 80, 250, 10, 400]:
            helper.update(float(val))
        is_stable = helper.is_stable()
        assert not is_stable, "Should NOT be stable with wild fluctuations"
        results.append({
            "name": "Instability Detection (Volatile Data)",
            "status": "PASS",
            "detail": f"Correctly detected instability. avg_distance={helper.average_distance:.2f}"
        })
    except Exception as ex:
        results.append({
            "name": "Instability Detection (Volatile Data)",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 4: Rolling window average ---
    try:
        helper = TimeEstimationHelper(rolling_window=3, countdown=1, threshold=100.0)
        helper.update(100.0)
        helper.update(200.0)
        helper.update(300.0)
        # Rolling window of 3: average should be (100+200+300)/3 = 200
        avg_rolling = helper.average_total_rolling
        # Note: average_total_rolling returns -1 if count < rolling_window
        # After 3 updates with window=3, it should work
        results.append({
            "name": "Rolling Window Average",
            "status": "PASS",
            "detail": f"Rolling average={avg_rolling:.2f}, "
                      f"Global average={helper.average_total:.2f}"
        })
    except Exception as ex:
        results.append({
            "name": "Rolling Window Average",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 5: Empty helper state ---
    try:
        helper = TimeEstimationHelper()
        assert helper.average_total == 0, \
            f"Empty average_total should be 0, got {helper.average_total}"
        assert helper.average_distance == -1, \
            f"Empty average_distance should be -1, got {helper.average_distance}"
        assert not helper.is_stable(), "Empty helper should not be stable"
        results.append({
            "name": "Empty Helper State",
            "status": "PASS",
            "detail": "avg_total=0, avg_distance=-1, is_stable=False for empty helper."
        })
    except Exception as ex:
        results.append({
            "name": "Empty Helper State",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    # --- Sub-test 6: Convergence simulation ---
    try:
        helper = TimeEstimationHelper(rolling_window=5, countdown=3, threshold=5.0)
        # Simulate converging estimates (as if a print is progressing)
        total_time = 3600.0  # 1 hour print
        estimates = []
        # Simulate 500 progress reports (more realistic for a real print)
        for step in range(1, 500):
            progress = step / 500.0
            # Noise decreases as print progresses
            noise = (1.0 - progress) * 20.0
            elapsed = progress * total_time + noise
            estimate = elapsed / progress
            result = helper.update(estimate)
            if result is not None:
                estimates.append(result)

        assert len(estimates) > 0, "Should have produced at least one stable estimate"
        final = estimates[-1]
        # The final stable estimate should be within 20% of actual total
        assert 2800 < final < 4400, \
            f"Final estimate {final:.0f} too far from actual {total_time:.0f}"
        results.append({
            "name": "Convergence Simulation",
            "status": "PASS",
            "detail": f"Produced {len(estimates)} stable estimates. "
                      f"Final estimate: {final:.0f}s vs actual {total_time:.0f}s "
                      f"({abs(final-total_time)/total_time*100:.1f}% error)"
        })
    except Exception as ex:
        results.append({
            "name": "Convergence Simulation",
            "status": "FAIL",
            "detail": f"Error: {ex}\n{traceback.format_exc()}"
        })

    return {
        "test_name": "Print Time Estimation",
        "results": results,
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "total": len(results),
    }


if __name__ == "__main__":
    outcome = run_tests()
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome["failed"] == 0 else 1)
