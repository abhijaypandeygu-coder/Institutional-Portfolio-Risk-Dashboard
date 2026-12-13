"""Matrix, covariance, and numerical stability verification helpers."""
import math
from typing import Sequence
import numpy as np


def assert_symmetric_matrix(matrix: Sequence[Sequence[float]], *, atol: float = 1e-8) -> None:
    """Verify a square 2D matrix is finite and symmetric."""
    arr = np.asarray(matrix, dtype=float)
    assert arr.ndim == 2 and arr.shape[0] == arr.shape[1], f"Expected square matrix, got {arr.shape}"
    assert np.all(np.isfinite(arr)), "Matrix contains NaN or Inf"
    assert np.allclose(arr, arr.T, atol=atol), "Matrix is not symmetric"


def assert_positive_semidefinite(matrix: Sequence[Sequence[float]], *, tol: float = -1e-8) -> None:
    """Verify all eigenvalues of a symmetric matrix are >= tol."""
    assert_symmetric_matrix(matrix)
    arr = np.asarray(matrix, dtype=float)
    eigvals = np.linalg.eigvalsh(arr)
    min_eig = float(np.min(eigvals))
    assert min_eig >= tol, f"Matrix is not PSD; min eigenvalue={min_eig} < {tol}"


def assert_correlation_matrix(matrix: Sequence[Sequence[float]], *, atol: float = 1e-6) -> None:
    """Verify a correlation matrix is symmetric, unit-diagonal, and bounded in [-1, 1]."""
    assert_symmetric_matrix(matrix, atol=atol)
    arr = np.asarray(matrix, dtype=float)
    assert np.all((arr >= -1.0 - atol) & (arr <= 1.0 + atol)), "Correlation entries outside [-1, 1]"
    assert np.allclose(np.diag(arr), 1.0, atol=atol), "Correlation diagonal is not 1.0"
    for val in arr.ravel():
        assert math.isfinite(float(val))
