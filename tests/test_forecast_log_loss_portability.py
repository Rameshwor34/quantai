"""Portable Bernoulli log loss: independent rational interval control."""
from decimal import ROUND_DOWN, localcontext
from fractions import Fraction
from math import nextafter

import pytest

from quantai.research.external_forecast_validation import EPSILON, _loss


def _log_positive_interval(x):
    """Rational bounds for ln(x), 1 <= x <= 2, via atanh series."""
    assert 1 <= x <= 2
    z = (x-1)/(x+1)
    acc = Fraction(0)
    power = z
    for i in range(70):
        acc += power/(2*i+1)
        power *= z*z
    lower = 2*acc
    # Remaining positive terms bounded by a geometric sum with the
    # smallest omitted denominator; all arithmetic is exact Fraction.
    upper = lower + 2*power/(141*(1-z*z))
    return lower, upper


def _binary64_reference(p, y):
    clipped = max(EPSILON, min(1.0-EPSILON, p))
    q = Fraction.from_float(clipped)
    x = q if y else 1-q
    exponent = 0
    while x < 1:
        x *= 2
        exponent += 1
    lo, hi = _log_positive_interval(x)
    ln2_lo, ln2_hi = _log_positive_interval(Fraction(2))
    a = exponent*ln2_lo-hi
    b = exponent*ln2_hi-lo
    # If both exact rational bounds round to the same binary64, the
    # enclosed mathematical result necessarily rounds to that value.
    expected = float(a)
    assert expected == float(b), "reference enclosure insufficient for unique rounding"
    return expected


@pytest.mark.parametrize("p",[
    0.0, nextafter(0.0, 1.0), nextafter(EPSILON, 0.0), EPSILON, nextafter(EPSILON, 1.0),
    0.35, 0.45, 0.5, 0.55, 0.75, 0.85, nextafter(1.0-EPSILON, 0.0),
    1.0-EPSILON, nextafter(1.0-EPSILON, 1.0), nextafter(1.0, 0.0), 1.0,
])
@pytest.mark.parametrize("y",[0,1])
def test_inverse_log_loss_correctly_rounded_for_independent_interval(p,y):
    expected=_binary64_reference(p,y)
    brier, loss, clipped=_loss(p,y)
    assert loss.hex()==expected.hex()
    assert brier==(p-y)*(p-y)
    assert clipped==(max(EPSILON,min(1.0-EPSILON,p))!=p)


def test_exact_binary64_regression_and_ambient_decimal_context():
    expected=_binary64_reference(0.45,0)
    assert expected.hex()=="0x1.3217b0fd2b117p-1"
    with localcontext() as context:
        context.prec=3
        context.rounding=ROUND_DOWN
        actual=_loss(0.45,0)
        assert context.prec==3 and context.rounding==ROUND_DOWN
    assert actual[1].hex()==expected.hex()
