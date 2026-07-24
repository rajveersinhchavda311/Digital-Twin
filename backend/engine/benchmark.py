"""Reproduces the IDF's Experimental Validation: runs configs A-D against the
5-phase synthetic benchmark, prints the per-phase mean-absolute-error table,
and writes a run artifact (JSON) plus a comparison chart (PNG) to backend/data/.

Usage: python -m engine.benchmark
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .baselines import run_always_full_retrain, run_always_incremental, run_no_correction
from .core import DriftCorrectionEngine
from .synthetic import generate_benchmark, phase_bounds

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def run_proposed_engine(sensor_values: np.ndarray, initial_parameter: float, seed: int = 7) -> dict:
    engine = DriftCorrectionEngine(initial_parameter=initial_parameter, rated_life_cycles=len(sensor_values), seed=seed)
    trajectory = np.zeros(len(sensor_values))
    cycle_log = []
    for i, v in enumerate(sensor_values):
        result = engine.step(float(v))
        trajectory[i] = result.twin_parameter_after
        cycle_log.append(
            {
                "cycle": result.cycle,
                "sensor_value": result.sensor_value,
                "twin_prediction": result.twin_prediction,
                "residual": result.residual,
                "drift_type": result.context.drift_type.value,
                "confidence": result.context.confidence,
                "lifecycle_stage": result.context.lifecycle_stage.value,
                "strategy": result.strategy.value,
                "delta_applied": result.delta_applied,
                "twin_parameter_after": result.twin_parameter_after,
                "committed": result.committed,
                "verification": result.verification,
            }
        )
    return {
        "trajectory": trajectory,
        "cycle_log": cycle_log,
        "ledger": engine.ledger,
        "summary": engine.summary(),
    }


def phase_mae(trajectory: np.ndarray, true_value: np.ndarray) -> dict:
    errors = np.abs(trajectory - true_value)
    result = {}
    for name, start, end in phase_bounds(len(true_value)):
        result[name] = float(np.mean(errors[start:end]))
    result["overall"] = float(np.mean(errors))
    return result


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    run = generate_benchmark()
    initial_parameter = 5.0

    a = run_no_correction(run.sensor_value, initial_parameter)
    b = run_always_full_retrain(run.sensor_value, initial_parameter)
    c = run_always_incremental(run.sensor_value, initial_parameter)
    d = run_proposed_engine(run.sensor_value, initial_parameter)

    results = {
        "A: No Correction": {"mae": phase_mae(a.trajectory, run.true_value), "reverts": 0, "retrains": 0},
        "B: Always Full Retrain": {"mae": phase_mae(b.trajectory, run.true_value), "reverts": 0, "retrains": b.retrains},
        "C: Always Incremental": {"mae": phase_mae(c.trajectory, run.true_value), "reverts": 0, "retrains": 0},
        "D: Proposed Engine": {
            "mae": phase_mae(d["trajectory"], run.true_value),
            "reverts": d["summary"]["revert_count"],
            "retrains": d["summary"]["retrain_count"],
        },
    }

    print(f"{'Configuration':<24}{'Stable':>8}{'Bias':>8}{'Step':>8}{'Cyclical':>10}{'Noisy':>8}{'Overall':>9}{'Reverts':>9}{'Retrains':>10}")
    for label, r in results.items():
        m = r["mae"]
        print(
            f"{label:<24}{m['stable']:>8.3f}{m['bias_drift']:>8.3f}{m['step_change']:>8.3f}"
            f"{m['cyclical']:>10.3f}{m['noisy_sensor']:>8.3f}{m['overall']:>9.3f}{r['reverts']:>9}{r['retrains']:>10}"
        )

    artifact = {
        "true_value": run.true_value.tolist(),
        "sensor_value": run.sensor_value.tolist(),
        "phase_labels": run.phase_labels,
        "trajectories": {
            "A: No Correction": a.trajectory.tolist(),
            "B: Always Full Retrain": b.trajectory.tolist(),
            "C: Always Incremental": c.trajectory.tolist(),
            "D: Proposed Engine": d["trajectory"].tolist(),
        },
        "results": results,
        "engine_cycle_log": d["cycle_log"],
        "engine_summary": d["summary"],
    }

    out_path = DATA_DIR / "benchmark_run.json"
    out_path.write_text(json.dumps(artifact, indent=2))
    print(f"\nSaved run artifact to {out_path}")

    try:
        _plot(run, a.trajectory, b.trajectory, c.trajectory, d["trajectory"])
    except ImportError:
        print("matplotlib not installed; skipping chart generation")


def _plot(run, a_traj, b_traj, c_traj, d_traj) -> None:
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    t = np.arange(len(run.true_value))

    ax1.plot(t, run.true_value, "k--", label="True asset value", linewidth=1.5)
    ax1.plot(t, run.sensor_value, color="lightgray", label="Raw sensor reading", linewidth=0.6)
    ax1.plot(t, a_traj, label="A: No Correction", linewidth=1)
    ax1.plot(t, b_traj, label="B: Always Full Retrain", linewidth=1)
    ax1.plot(t, c_traj, label="C: Always Incremental", linewidth=1)
    ax1.plot(t, d_traj, label="D: Proposed Engine", linewidth=1.4, color="green")
    for _, start, _ in phase_bounds(len(run.true_value))[1:]:
        ax1.axvline(start, color="gray", linestyle=":", linewidth=0.7)
    ax1.set_ylabel("Parameter value")
    ax1.set_title("Digital twin parameter tracking under injected drift (synthetic benchmark)")
    ax1.legend(fontsize=8)

    ax2.plot(t, np.abs(a_traj - run.true_value), label="A: No Correction", linewidth=1)
    ax2.plot(t, np.abs(b_traj - run.true_value), label="B: Always Full Retrain", linewidth=1)
    ax2.plot(t, np.abs(c_traj - run.true_value), label="C: Always Incremental", linewidth=1)
    ax2.plot(t, np.abs(d_traj - run.true_value), label="D: Proposed Engine", linewidth=1.4, color="green")
    for _, start, _ in phase_bounds(len(run.true_value))[1:]:
        ax2.axvline(start, color="gray", linestyle=":", linewidth=0.7)
    ax2.set_ylabel("Absolute tracking error")
    ax2.set_xlabel("Time step")
    ax2.legend(fontsize=8)

    fig.tight_layout()
    out_path = DATA_DIR / "comparison_plot.png"
    fig.savefig(out_path, dpi=130)
    print(f"Saved comparison chart to {out_path}")


if __name__ == "__main__":
    main()
