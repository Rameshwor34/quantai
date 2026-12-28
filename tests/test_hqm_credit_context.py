from decimal import Decimal

import pytest

from quantai.data.hqm_credit_context import (
    AGGREGATIONS,
    MONTHS,
    TITLES,
    Curve,
    check_irs,
    paired_context,
    parse_irs_table,
    parse_sheet,
    percent_bp,
)


@pytest.mark.parametrize(("value", "bp"), [(1.25, 125), ("-0.01", -1), (0, 0),
                                           (Decimal("4.20"), 420)])
def test_exact_percent_conversion(value, bp):
    assert percent_bp(value) == bp


@pytest.mark.parametrize("value", [True, None, "", "nan", "inf", "-100", 100, 0.001, "1.005", {}])
def test_no_coercion_or_unpublished_precision(value):
    with pytest.raises(ValueError):
        percent_bp(value)


class Sheet:
    nrows, ncols = 206, 62

    def __init__(self):
        self.overrides = {}

    def cell_value(self, row, col):
        if (row, col) in self.overrides:
            return self.overrides[row, col]
        if (row, col) == (0, 0):
            return TITLES["HQM"]
        if (row, col) == (1, 0):
            return AGGREGATIONS["average"]
        if (row, col) == (4, 0):
            return "Maturity"
        if row == 3 and col >= 2 and (col - 2) % 12 == 0:
            return str(2019 + (col - 2) // 12)
        if row == 4 and col >= 2:
            return MONTHS[(col - 2) % 12]
        if row >= 6:
            if col == 0:
                return (row - 5) / 2
            if col >= 2:
                return 3.21
        return ""

    def cell_type(self, row, col):
        return 2 if type(self.cell_value(row, col)) in (float, int) else 1


def test_strict_workbook_rectangular_grid():
    c = parse_sheet(Sheet(), "HQM", "average", 2019)
    assert len(c.cells) == 12000
    assert c.cells["2019-01", 1] == c.cells["2023-12", 200] == 321


@pytest.mark.parametrize(("where", "bad"), [((0, 0), TITLES["TNC"]), ((1, 0), AGGREGATIONS["eom"]),
                                            ((3, 2), 2019), ((4, 2), "Feb"), ((3, 3), "2019"),
                                            ((6, 0), 1), ((6, 2), ""), ((205, 61), "3.21"),
                                            ((205, 61), 3.211), ((4, 0), "Year")])
def test_workbook_invalid_cells_stop(where, bad):
    sh = Sheet()
    sh.overrides[where] = bad
    with pytest.raises(ValueError):
        parse_sheet(sh, "HQM", "average", 2019)


def irs_table():
    lines = ["Monthly Yield Curve for May 2019", "Derived from May 2019 Data",
             "Maturity Yield " * 5]
    for i in range(1, 41):
        lines.append(" ".join(f"{(i + 40 * b) / 2:.1f} 3.21" for b in range(5)))
    return "\n".join(lines)


def test_independent_irs_all_200_tenors():
    source = parse_irs_table(irs_table(), "May 2019")
    assert len(source) == 200 and set(source.values()) == {321}
    assert check_irs(parse_sheet(Sheet(), "HQM", "average", 2019), "2019-05", source) == 200


@pytest.mark.parametrize("transform", [
    lambda s: s.replace("May 2019 Data", "April 2019 Data"),
    lambda s: s.replace("Monthly Yield Curve for May 2019", "Wrong heading"),
    lambda s: s + "\nMonthly Yield Curve for May 2019",
    lambda s: "\n".join(s.splitlines()[:-1]),
    lambda s: s.replace("0.5 3.21", "1.0 3.21", 1),
    lambda s: s.replace("3.21", "3.211", 1),
    lambda s: s.replace("Maturity Yield", "Date Value", 1),
    lambda s: s + "\n" + s.splitlines()[-1],
])
def test_irs_schema_mismatch_stops(transform):
    with pytest.raises(ValueError):
        parse_irs_table(transform(irs_table()), "May 2019")


@pytest.mark.parametrize("mode", ["missing", "mismatch", "wrong_month", "wrong_aggregation"])
def test_irs_no_silent_revision_or_mismatch(mode):
    c = parse_sheet(Sheet(), "HQM", "average", 2019)
    published = parse_irs_table(irs_table(), "May 2019")
    month = "2019-05"
    if mode == "missing":
        del published[1]
    elif mode == "mismatch":
        published[1] += 1
    elif mode == "wrong_month":
        month = "2018-05"
    elif mode == "wrong_aggregation":
        c = Curve("HQM", "eom", c.cells)
    with pytest.raises(ValueError):
        check_irs(c, month, published)


KEY = ("2019-05", 10)


def curves():
    return (Curve("HQM", "average", {KEY: 300}), Curve("TNC", "average", {KEY: 310}),
            Curve("HQM", "eom", {KEY: 320}), Curve("TNC", "eom", {KEY: 300}))


def test_matched_spread_preserves_negative_and_signed_aggregation_difference():
    assert paired_context(*curves(), ("2019-05",), (10,)) == [
        {"month": "2019-05", "half_years": 10, "average_spread_bp": -10,
         "eom_spread_bp": 20, "eom_minus_average_bp": 30}]


@pytest.mark.parametrize(("months", "tenors"), [((), (10,)), (("2019-05", "2019-05"), (10,)),
                                                (("2019-06", "2019-05"), (10,)),
                                                (("2019-06",), (10,)), (("2019-05",), (12,)),
                                                (("2019-05",), (10, 10)), (("2019-05",), (True,)),
                                                (("2019-05",), (0,)), (("2019-05",), ())])
def test_no_missing_or_misaligned_comparison(months, tenors):
    with pytest.raises(ValueError):
        paired_context(*curves(), months, tenors)


def test_no_swap_end_of_month_and_average():
    a, b, c, d = curves()
    with pytest.raises(ValueError):
        paired_context(c, b, a, d, ("2019-05",), (10,))


@pytest.mark.parametrize("key,bp", [(("2019-13", 10), 10), (("2019-01", 0), 10),
                                    (("2019-01", 201), 10), (("2019-01", 10), True),
                                    (("2019-01", 10), 10000), (("2019-01", 10), 1.2)])
def test_curve_keys_and_units_guarded(key, bp):
    with pytest.raises(ValueError):
        Curve("HQM", "average", {key: bp})
