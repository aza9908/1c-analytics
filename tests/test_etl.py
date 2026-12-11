"""ETL loader logic that does not need 1C or Postgres."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from etl.loaders import inventory, receipts

ALMATY = ZoneInfo("Asia/Almaty")


def test_receipts_start_from_uses_lookback():
    last = datetime(2026, 3, 10, 14, 30, tzinfo=ALMATY)
    assert receipts.start_from(last, lookback_days=3) == "2026-03-07T14:30:00"
    assert receipts.start_from(last, lookback_days=0) == "2026-03-10T14:30:00"


def test_receipts_start_from_converts_to_almaty_wall_clock():
    last = datetime(2026, 3, 10, 9, 0, tzinfo=ZoneInfo("UTC"))  # 14:00 in Almaty
    assert receipts.start_from(last, lookback_days=1) == "2026-03-09T14:00:00"


def test_receipts_start_from_without_watermark():
    assert receipts.start_from(None) == receipts.DEFAULT_START


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append(sql.strip().split()[0].upper() + " " + sql.split("INTO")[-1].split()[0]
                        if "INTO" in sql else sql.strip())


class FakeConn:
    def __init__(self):
        self.log = []
        self.commits = 0

    def cursor(self):
        return FakeCursor(self.log)

    def commit(self):
        self.commits += 1


def test_replace_inventory_deletes_then_inserts_without_committing():
    conn = FakeConn()
    batches = [[{"Склад_Key": "a"}], [{"Склад_Key": "b"}]]
    inventory.replace_inventory(conn, batches, date(2026, 3, 10))
    assert conn.log[0] == "DELETE FROM mart.inventory;"
    assert not any("TRUNCATE" in s for s in conn.log)
    assert conn.log[1:] == [
        "INSERT raw.inventory_snapshots",
        "INSERT mart.inventory",
        "INSERT raw.inventory_snapshots",
        "INSERT mart.inventory",
    ]
    assert conn.commits == 0  # the caller commits once, after everything


def test_replace_inventory_with_no_rows_still_clears_in_the_same_transaction():
    conn = FakeConn()
    inventory.replace_inventory(conn, [], date(2026, 3, 10))
    assert conn.log == ["DELETE FROM mart.inventory;"]
    assert conn.commits == 0
