"""Independent cluster-bootstrap driver; reads only the verified repository.
No compute-seat scripts, start vectors, or draws are used.
Outputs are exclusive-create files in this script's folder.
"""
from __future__ import annotations
import os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse
import csv
import hashlib
import json
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import scipy

ROOT = Path(os.environ['LIMIT_REPO_ROOT'])
DEST = Path(os.environ['LIMIT_BOOTSTRAP_OUTPUT'])/'independent'
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
import rtdist as R

SEED = 9055282026
REPLICATES = 2000
LABELS = ("WCH2013", "WCH2022")
def comparison_targets():
    # Targets are read only after this independent computation has finished.
    import pandas as pd
    base=Path(os.environ['LIMIT_BOOTSTRAP_OUTPUT'])
    a=pd.read_csv(base/'limits_bootstrap.csv').set_index('championship')
    b=pd.read_csv(base/'bootstrap_comparisons.csv').set_index('row_id')
    return {'WCH2022':tuple(a.loc['WCH2022',['ci95_low_ms','ci95_high_ms']]),
            'WCH2013':tuple(a.loc['WCH2013',['ci95_low_ms','ci95_high_ms']]),
            'Moscow_minus_Eugene':tuple(b.loc['D001',['ci95_low_ms','ci95_high_ms']])}


def no_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.bind", "urllib.Request"):
        raise RuntimeError("Network access is prohibited in this check.")
sys.addaudithook(no_network)

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def fit_value(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with np.errstate(all="ignore"):
            # Default source starting values are calculated afresh from EACH sample.
            # No original bootstrap seat's starting vectors or fits are imported.
            fit = R.fit_family(x, "exgauss", lo=0.1, hi=0.3, start=None)
            value = 1000.0 * R.quantile("exgauss", fit.params, 0.001)
    converged = bool(fit.extra["converged"]) and np.isfinite(value)
    return fit, float(value), converged

def fit_job(job):
    label, index, sample, cluster_hash = job
    try:
        fit, value, converged = fit_value(sample)
        return {
            "championship": label,
            "draw": index,
            "sample_starts": len(sample),
            "cluster_selection_sha256": cluster_hash,
            "converged": converged,
            "candidate_limit_ms": value,
            "limit_ms": value if converged else None,
            "mu": fit.params["mu"],
            "sigma": fit.params["sigma"],
            "tau": fit.params["tau"],
            "loglik": fit.loglik,
            "exception": "",
        }
    except Exception as exc:
        return {
            "championship": label, "draw": index, "sample_starts": len(sample),
            "cluster_selection_sha256": cluster_hash, "converged": False,
            "candidate_limit_ms": None, "limit_ms": None,
            "mu": None, "sigma": None, "tau": None, "loglik": None,
            "exception": type(exc).__name__,
        }

def get_samples():
    import common as C
    raw, used_rt = C.load_rt(False)
    races, used_races = C.load_races(False)
    merged = C.attach_races(C.dedupe_sources(raw), races)
    data = merged.loc[C.valid_rt_mask(merged)].copy()
    keys = data["athlete_key"].astype(object)
    missing = keys.isna() | keys.astype(str).eq("None")
    data["athlete_id2"] = np.where(missing, "anon_" + data.index.astype(str), keys.astype(str))
    used = used_rt + used_races
    assert len(data) == 6408 and not data["is_fs"].any()
    male = data[data["sex"].eq("M")]
    points, samples = {}, {}
    for label in LABELS:
        part = male[male["comp_year"].eq(label)].copy()
        values = part["rt_s"].to_numpy(dtype=float)
        # Integer factorization is internal only; no athlete identifiers are written.
        codes, keys = __import__("pandas").factorize(part["athlete_id2"], sort=True)
        blocks = [np.flatnonzero(codes == k) for k in range(len(keys))]
        fit, point, okay = fit_value(values)
        assert okay, (label, "point fit failed")
        points[label] = {
            "point_ms": point, "params": fit.params, "loglik": fit.loglik,
            "starts": len(values), "clusters": len(blocks),
            "races": int(part["race_id"].nunique()),
            "anonymous_singleton_clusters": sum(
                str(key).startswith("anon_") and len(blocks[k]) == 1
                for k, key in enumerate(keys)
            ),
            "cluster_size_counts": {
                str(size): sum(len(block) == size for block in blocks)
                for size in sorted({len(block) for block in blocks})
            },
            "round_counts": {str(k): int(v) for k, v in part["round"].value_counts().items() if v},
            "values_sha256": hashlib.sha256(values.astype("<f8").tobytes()).hexdigest(),
        }
        samples[label] = (values, blocks)
    assert points["WCH2013"]["starts"] == 117
    assert points["WCH2022"]["starts"] == 258
    assert abs(points["WCH2013"]["point_ms"] - 123.611) < 0.0005
    assert abs(points["WCH2022"]["point_ms"] - 93.448) < 0.0005
    paths = list(used) + [SRC / name for name in
                            ("rtdist.py", "systematic.py", "common.py", "_env.py", "fp_models.py", "lmm.py")]
    return points, samples, {str(p.relative_to(ROOT)): digest(p) for p in paths}

def summary(values, point):
    a = np.asarray(values, dtype=float)
    q = np.quantile(a, [0.025, 0.5, 0.975], method="linear")
    return {
        "point_ms": point, "usable": len(a),
        "low_ms": float(q[0]), "median_ms": float(q[1]), "high_ms": float(q[2]),
        "mean_ms": float(a.mean()), "sd_ms": float(a.std(ddof=1)),
        "mean_minus_point_ms": float(a.mean() - point),
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    points, samples, hashes_before = get_samples()
    print(json.dumps({"points": points, "seed": SEED}), flush=True)
    if args.check_only:
        return
    draw_path = DEST / "check_limit_ci_independent_b.csv"
    result_path = DEST / "check_limit_ci_independent_b.json"
    for path in (draw_path, result_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path.name}")
    begin = time.perf_counter()
    def jobs():
        for label in LABELS:
            values, blocks = samples[label]
            rng = np.random.Generator(np.random.PCG64DXSM(
                np.random.SeedSequence([SEED, int(label[-4:])])))
            for index in range(REPLICATES):
                chosen = rng.integers(len(blocks), size=len(blocks), dtype=np.int64)
                selected_rows = np.concatenate([blocks[int(k)] for k in chosen])
                yield (label, index, values[selected_rows],
                       hashlib.sha256(chosen.astype("<i8").tobytes()).hexdigest())
    rows = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for count, row in enumerate(pool.map(fit_job, jobs(), chunksize=10), 1):
            rows.append(row)
            if count % 500 == 0:
                print(json.dumps({"fits_finished": count, "of": 2 * REPLICATES,
                                  "elapsed_seconds": time.perf_counter() - begin}), flush=True)
    grouped = {label: {r["draw"]: r for r in rows if r["championship"] == label}
               for label in LABELS}
    results = {}
    for label in LABELS:
        good = [r["limit_ms"] for r in grouped[label].values() if r["converged"]]
        results[label] = summary(good, points[label]["point_ms"])
        results[label]["attempted"] = REPLICATES
        results[label]["failed"] = REPLICATES - len(good)
    differences = [
        grouped["WCH2013"][i]["limit_ms"] - grouped["WCH2022"][i]["limit_ms"]
        for i in range(REPLICATES)
        if grouped["WCH2013"][i]["converged"] and grouped["WCH2022"][i]["converged"]
    ]
    results["Moscow_minus_Eugene"] = summary(
        differences, points["WCH2013"]["point_ms"] - points["WCH2022"]["point_ms"])
    results["Moscow_minus_Eugene"]["attempted"] = REPLICATES
    results["Moscow_minus_Eugene"]["failed"] = REPLICATES - len(differences)
    targets=comparison_targets()
    for label, result in results.items():
        low, high = targets[label]
        result["reported_low_ms"] = low
        result["reported_high_ms"] = high
        result["low_endpoint_abs_difference_ms"] = abs(result["low_ms"] - low)
        result["high_endpoint_abs_difference_ms"] = abs(result["high_ms"] - high)
        result["both_ends_within_1_5_ms"] = (
            result["low_endpoint_abs_difference_ms"] <= 1.5 and
            result["high_endpoint_abs_difference_ms"] <= 1.5)
    for relative, value in hashes_before.items():
        assert digest(ROOT / relative) == value, ("input changed", relative)
    with draw_path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    payload = {
        "seed": SEED, "rng": "PCG64DXSM", "stream_key": "[seed, championship year]",
        "replicates_per_championship": REPLICATES,
        "bootstrap_unit": "athlete_id2 cluster within championship, all starts and multiplicities retained",
        "fitter": "verified src/rtdist.py fit_family(start=None); new default starts in each resample",
        "quantile": "untruncated exgauss ppf(0.001), likelihood truncated at 0.100 and 0.300 s",
        "failure_policy": "source convergence flag; omit failed fits; difference requires both same-index fits",
        "percentile_interpolation": "linear",
        "points": points, "results": results, "input_sha256": hashes_before,
        "driver_sha256": digest(__file__), "draws_sha256": digest(draw_path),
        "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__},
        "elapsed_seconds": time.perf_counter() - begin,
        "all_three_intervals_reproduced": all(
            r["both_ends_within_1_5_ms"] for r in results.values()),
    }
    with result_path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"results": results, "elapsed_seconds": payload["elapsed_seconds"],
                      "all_three_intervals_reproduced": payload["all_three_intervals_reproduced"]}),
          flush=True)

if __name__ == "__main__":
    main()
