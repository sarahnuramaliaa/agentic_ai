from datetime import date, timedelta

from app.agent.guardrails import evaluate_booking_guardrail as cek

RAKA = {"nim": "2301001", "name": "Raka", "fine_amount": 0}


def _hari(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


def test_booking_terlalu_jauh_butuh_persetujuan():
    need, reason = cek(RAKA, 9, 11, _hari(10))
    assert need is True
    assert "hari ke depan" in reason


def test_booking_besok_lolos():
    need, _ = cek(RAKA, 9, 11, _hari(1))
    assert need is False


def test_batas_tepat_7_hari_lolos():
    need, _ = cek(RAKA, 9, 11, _hari(7))
    assert need is False
