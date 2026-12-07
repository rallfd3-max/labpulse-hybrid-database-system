import pytest
from datetime import datetime, timezone, timedelta
from pydantic import ValidationError
from app.rules import evaluate, TRANSITIONS
from app.schemas import Booking, SensorConfig, StockInput


@pytest.mark.parametrize(
    "t,v,w,expected",
    [
        (40, 1, 500, 100),
        (60, 2, 500, 94),
        (55, 4, 500, 90),
        (55, 2, 950, 96),
        (200, 50, 3000, 0),
    ],
)
def test_health_formula(t, v, w, expected):
    assert (
        evaluate({"temperature": t, "vibration": v, "power": w}, 1000)["health_score"]
        == expected
    )


@pytest.mark.parametrize(
    "t,v,severity",
    [
        (80, 2, "CRITICAL"),
        (81, 2, "CRITICAL"),
        (40, 8.1, "CRITICAL"),
        (40, 1, "NORMAL"),
    ],
)
def test_hard_thresholds(t, v, severity):
    assert (
        evaluate({"temperature": t, "vibration": v, "power": 500}, 1000)["severity"]
        == severity
    )


def test_anomaly_direction_and_no_data():
    config = {
        "sensors": [
            {
                "sensor_code": "x",
                "direction": "low",
                "baseline": 10,
                "warning_threshold": 5,
                "critical_threshold": 1,
                "weight": 2,
                "unit": "Hz",
                "component": "Motor",
                "metric": "frequency",
            }
        ]
    }
    m = {"temperature": 40, "vibration": 1, "power": 500}
    assert evaluate(m, 1000, config)["anomaly_index"] is None
    for value, index in [(6, 0), (5, 0), (3, 50), (1, 100), (0, 100)]:
        assert (
            evaluate(
                {
                    **m,
                    "sensor_readings": [
                        {"sensor_code": "x", "unit": "Hz", "value": value}
                    ],
                },
                1000,
                config,
            )["anomaly_index"]
            == index
        )
    assert (
        evaluate(
            {
                **m,
                "sensor_readings": [{"sensor_code": "x", "unit": "mm/s", "value": 0}],
            },
            1000,
            config,
        )["anomaly_index"]
        is None
    )


def test_no_fake_components():
    result = evaluate(
        {"temperature": 40, "vibration": 1, "power": 500}, 1000, {"sensors": []}
    )
    assert result["anomaly_index"] is None


def test_invalid_thresholds():
    with pytest.raises(ValidationError):
        SensorConfig(
            sensor_code="x",
            component="x",
            metric="x",
            unit="Hz",
            baseline=1,
            warning_threshold=5,
            critical_threshold=3,
            weight=1,
        )


def test_dates_utc_and_half_open():
    b = Booking(
        equipment_id="x",
        start_at="2030-01-01T10:00:00+08:00",
        end_at="2030-01-01T11:00:00+08:00",
        purpose="Test",
    )
    assert b.start_at.hour == 2 and b.start_at.utcoffset() == timedelta(0)
    for start, end in [
        ("2030-01-01T10:00:00Z", "2030-01-01T10:00:00Z"),
        ("2030-01-01T10:00:00", "2030-01-01T11:00:00"),
    ]:
        with pytest.raises(ValidationError):
            Booking(equipment_id="x", start_at=start, end_at=end, purpose="Test")


def test_closed_is_terminal():
    assert TRANSITIONS["CLOSED"] == set()


def test_low_health_is_critical_even_without_configured_sensors():
    result = evaluate(
        {"temperature": 70, "vibration": 6, "power": 1500}, 1000, {"sensors": []}
    )
    assert result["health_score"] == 36 and result["severity"] == "CRITICAL"


def test_stock_input_requires_ticket_and_nonzero():
    with pytest.raises(ValidationError):
        StockInput(spare_part_id="p", kind="ISSUE", quantity=1, note="test")
    with pytest.raises(ValidationError):
        StockInput(spare_part_id="p", kind="ADJUSTMENT", quantity=0, note="test")
