"""L4 is the negative control; the audit has to show that it really changes the input."""

import pandas as pd

from swsn.corrupt import Corrupted, load_ladder
from swsn.l4audit import _column_change, _follow, audit_frame


def _frame() -> pd.DataFrame:
    return pd.DataFrame({
        "order_id": [f"o{i}" for i in range(30)],
        "payment_type": ["credit_card", "boleto"] * 15,
        "amount": [float(i) for i in range(30)],
    })


def test_column_change_counts_changed_cells_and_new_distinct_values():
    before = pd.Series(["a", "b", "a"])
    after = pd.Series(["a", "c", "a"])
    change = _column_change(before, after)
    assert change["changed_cells"] == 1
    assert change["fraction_changed"] == 1 / 3
    assert change["new_distinct"] == 1


def test_renamed_columns_are_still_followed():
    corrupted = Corrupted(
        df=pd.DataFrame({"ord_id": [1, 2], "other": [3, 4]}),
        level="L1",
        rename_map={"order_id": "ord_id"},
        applied=["rename_abbreviate"],
    )
    followed, note = _follow(corrupted, "order_id")
    assert note == "" and followed is not None
    assert list(followed) == [1, 2]


def test_a_duplicated_header_is_reported_not_guessed():
    """L1 may give two columns the same name on purpose; the audit must say so."""
    corrupted = Corrupted(
        df=pd.DataFrame([[1, 2]], columns=["x", "x"]),
        level="L1",
        rename_map={"order_id": "x"},
        applied=["duplicate_header"],
    )
    followed, note = _follow(corrupted, "order_id")
    assert followed is None
    assert note == "ambiguous_header"


def test_audit_covers_every_l4_operator_and_the_additional_change():
    rows = audit_frame(_frame(), seed=42, ladder=load_ladder())
    scopes = {row["scope"] for row in rows}
    assert {"L3_cumulative", "L4_cumulative", "L4_additional"} <= scopes
    assert "operator:category_recode" in scopes
    assert "operator:translate_values" in scopes

    recode = [row for row in rows if row["scope"] == "operator:category_recode"]
    # A categorical column with two values must be recoded; the numeric column has more
    # than 50 distinct values and is left alone by design.
    categorical = [row for row in recode if row["column"] == "payment_type"]
    assert categorical and categorical[0]["changed_cells"] > 0


def test_split_diagnostics_use_nonempty_independent_samples(monkeypatch, tmp_path):
    from swsn import distribution_repro, l4audit

    protocol = tmp_path / "protocol.yaml"
    protocol.write_text("pairs: [instacart_prior__train]\n", encoding="utf-8")
    keys = {"order_products__prior": [1, 2], "order_products__train": [3, 4]}

    def load_split(dataset, table):
        assert dataset == "instacart"
        return pd.DataFrame({"order_id": keys[table], "product_id": [10, 20]})

    original = l4audit.correspondence_rows
    seen = []

    def check_target(l3, l4, gt, target, threshold):
        seen.extend(target["order_id"])
        return original(l3, l4, gt, target, threshold)

    monkeypatch.setattr(l4audit, "load_table", load_split)
    monkeypatch.setattr(l4audit, "correspondence_rows", check_target)
    monkeypatch.setattr(distribution_repro, "load_table", load_split)
    l4audit.run(protocol_path=protocol, out=tmp_path)
    result = distribution_repro.run(protocol_path=protocol, out=tmp_path)
    assert seen == [3, 4]
    assert result.iloc[0]["n_rows_b"] == 2
    assert result.iloc[0]["sampling"] == "independent_keys"
