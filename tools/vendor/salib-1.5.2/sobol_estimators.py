# Extracted from SALib/analyze/sobol.py at 55e7079a93c05b216e3b4dac99977be788a08cb2.
# Unmodified estimator definitions, with their minimal imports. See LICENSE.
from warnings import warn

import numpy as np

CONST_RESULT_MSG = (
    "Constant values encountered, indicating model evaluations "
    "(or subset of evaluations) produced identical values."
)


def first_order(A, AB, B):
    """
    First order estimator following Saltelli et al. 2010 CPC, normalized by
    sample variance
    """
    y = np.r_[A, B]
    if np.ptp(y) == 0:
        warn(CONST_RESULT_MSG)
        return np.array([0.0])

    return np.mean(B * (AB - A), axis=0) / np.var(y, axis=0)


def total_order(A, AB, B):
    """
    Total order estimator following Saltelli et al. 2010 CPC, normalized by
    sample variance
    """
    y = np.r_[A, B]
    if np.ptp(y) == 0:
        warn(CONST_RESULT_MSG)
        return np.array([0.0])

    return 0.5 * np.mean((A - AB) ** 2, axis=0) / np.var(y, axis=0)
