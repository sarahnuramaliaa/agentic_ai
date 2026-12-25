from datetime import date, timedelta

import pytest

from app import config
from app.db.seed import seed_db
from app.services import library_service as svc


@pytest.fixture()
def db(tmp_path, monkeypatch):
    settings = config.get_settings()
    monkeypatch.setattr(settings, "pdf_output_dir", str(tmp_path))
    path = tmp_path / "t.db"
    seed_db(path)
    return path


def _book(db):
    besok = (date.today() + timedelta(days=1)).isoformat()
    return svc.book_room("2301001", "RM-A", besok, 9, 11, 4, "Rapat", db_path=db)


def test_pemilik_bisa_batal_dan_booking_ulang(db):
    lama = _book(db)
    assert svc.cancel_booking(lama["booking_id"], "2301001", db_path=db)["status"] == "CANCELLED"
    baru = _book(db)
    assert baru["booking_id"] != lama["booking_id"]
    assert baru["idempotent_replay"] is False


def test_orang_lain_tidak_bisa_batal(db):
    with pytest.raises(svc.BusinessRuleError):
        svc.cancel_booking("BG-SEED01", "2301001", db_path=db)


def test_tidak_bisa_batal_dua_kali(db):
    bid = _book(db)["booking_id"]
    svc.cancel_booking(bid, "2301001", db_path=db)
    with pytest.raises(svc.BusinessRuleError):
        svc.cancel_booking(bid, "2301001", db_path=db)
