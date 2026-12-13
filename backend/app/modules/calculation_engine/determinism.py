"""M20.06 Deterministic Scenario Execution, Reproducible RNG & Environment Manifest."""
import hashlib
import json
import platform
import subprocess
import sys
from typing import Any, Dict, List
import numpy as np
import pandas as pd
import scipy


def create_reproducible_rng(seed: int) -> np.random.Generator:
    """Create an isolated PCG64 Generator instance (never uses global np.random)."""
    return np.random.Generator(np.random.PCG64(seed))


def spawn_parallel_rngs(seed: int, num_streams: int) -> List[np.random.Generator]:
    """
    Deterministically partition a master seed into `num_streams` independent
    PCG64 child generators using numpy.random.SeedSequence.
    """
    if num_streams < 1:
        raise ValueError("num_streams must be >= 1.")
    ss = np.random.SeedSequence(seed)
    children = ss.spawn(num_streams)
    return [np.random.Generator(np.random.PCG64(c)) for c in children]


def simulate_correlated_normal_paths(
    seed: int,
    mean_vector: List[float],
    cov_matrix: List[List[float]],
    num_paths: int,
    num_streams: int = 1,
) -> np.ndarray:
    """
    Reproducibly simulate correlated multivariate normal paths using Cholesky decomposition
    and partitioned PCG64 streams.
    """
    mu = np.asarray(mean_vector, dtype=float)
    sigma = np.asarray(cov_matrix, dtype=float)
    chol = np.linalg.cholesky(sigma)

    rngs = spawn_parallel_rngs(seed, num_streams)
    base_count = num_paths // num_streams
    rem = num_paths % num_streams

    chunks: List[np.ndarray] = []
    for idx, rng in enumerate(rngs):
        n_i = base_count + (1 if idx < rem else 0)
        if n_i == 0:
            continue
        z = rng.standard_normal((n_i, len(mu)))
        chunks.append(mu + z @ chol.T)

    return np.vstack(chunks)


def get_environment_manifest() -> Dict[str, Any]:
    """Capture execution environment metadata (excluding all secrets/credentials)."""
    git_commit = "unknown"
    try:
        git_commit = (
            subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL)
            .decode("utf-8")
            .strip()
        )
    except Exception:
        pass

    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scipy_version": scipy.__version__,
        "rng_bit_generator": "PCG64",
        "git_commit": git_commit,
    }


def compute_canonical_hash(payload: Dict[str, Any]) -> str:
    """Deterministic SHA-256 hash of JSON-serialized calculation inputs/outputs."""
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
