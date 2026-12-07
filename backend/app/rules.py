RULE_VERSION = "teaching-rules-v1"
DEFAULT_SENSORS = [
    {
        "sensor_code": "temperature",
        "component": "Cooling",
        "metric": "temperature",
        "unit": "℃",
        "direction": "high",
        "baseline": 40,
        "warning_threshold": 65,
        "critical_threshold": 80,
        "weight": 2,
    },
    {
        "sensor_code": "power",
        "component": "Power supply",
        "metric": "power",
        "unit": "W",
        "direction": "high",
        "baseline": 500,
        "warning_threshold": 900,
        "critical_threshold": 1200,
        "weight": 1,
    },
    {
        "sensor_code": "motor",
        "component": "Motor Drive",
        "metric": "vibration",
        "unit": "mm/s",
        "direction": "high",
        "baseline": 1,
        "warning_threshold": 4,
        "critical_threshold": 8,
        "weight": 2,
    },
    {
        "sensor_code": "gear_high",
        "component": "Gearbox High Speed Shaft",
        "metric": "vibration",
        "unit": "mm/s",
        "direction": "high",
        "baseline": 1,
        "warning_threshold": 4,
        "critical_threshold": 8,
        "weight": 1,
    },
    {
        "sensor_code": "gear_low",
        "component": "Gearbox Low Speed Shaft",
        "metric": "vibration",
        "unit": "mm/s",
        "direction": "high",
        "baseline": 1,
        "warning_threshold": 4,
        "critical_threshold": 8,
        "weight": 1,
    },
]
TRANSITIONS = {
    "NEW": {"ASSIGNED"},
    "ASSIGNED": {"IN_PROGRESS"},
    "IN_PROGRESS": {"VERIFY"},
    "VERIFY": {"IN_PROGRESS", "RESOLVED"},
    "RESOLVED": {"CLOSED"},
    "CLOSED": set(),
}


def evaluate(metrics, rated_power, config=None):
    config = config or {}
    penalties = {
        "temperature": max(0, metrics["temperature"] - 55) * 1.2,
        "vibration": max(0, metrics["vibration"] - 2) * 5,
        "power": max(0, metrics["power"] / rated_power - 0.85) * 40,
    }
    health = round(max(0, 100 - sum(penalties.values())), 2)
    readings = {s["sensor_code"]: s for s in metrics.get("sensor_readings", [])}
    for key, unit in [("temperature", "℃"), ("power", "W")]:
        readings.setdefault(key, {"value": metrics[key], "unit": unit})
    # A generic vibration measurement does not invent three component readings.
    sensors = config.get("sensors", DEFAULT_SENSORS)
    weighted = weights = 0
    findings = []
    for s in sensors:
        r = readings.get(s["sensor_code"])
        if not r or r["unit"] != s["unit"]:
            continue
        v = r["value"]
        w = s["warning_threshold"]
        c = s["critical_threshold"]
        d = max(0, min(1, (v - w) / (c - w)))
        weighted += s["weight"] * d
        weights += s["weight"]
        abnormal = v >= w if s["direction"] == "high" else v <= w
        if abnormal:
            findings.append(
                {
                    "sensor_code": s["sensor_code"],
                    "component": s["component"],
                    "metric_name": s["metric"],
                    "observed_value": v,
                    "threshold_value": c if d >= 1 else w,
                    "unit": s["unit"],
                    "severity": "CRITICAL" if d >= 1 else "WARNING",
                }
            )
    hard = metrics["temperature"] > config.get("temperature_critical", 80) or metrics[
        "vibration"
    ] > config.get("vibration_critical", 8)
    if hard and not any(f["severity"] == "CRITICAL" for f in findings):
        key = (
            "temperature"
            if metrics["temperature"] > config.get("temperature_critical", 80)
            else "vibration"
        )
        findings.append(
            {
                "sensor_code": key,
                "component": "Device",
                "metric_name": key,
                "observed_value": metrics[key],
                "threshold_value": config.get(
                    key + "_critical", 80 if key == "temperature" else 8
                ),
                "unit": "℃" if key == "temperature" else "mm/s",
                "severity": "CRITICAL",
            }
        )
    if health < 60 and not findings:
        findings.append(
            {
                "sensor_code": "health",
                "component": "Device",
                "metric_name": "health_score",
                "observed_value": health,
                "threshold_value": 40 if health < 40 else 60,
                "unit": "score",
                "severity": "CRITICAL" if health < 40 else "WARNING",
            }
        )
    severity = (
        "CRITICAL"
        if hard or any(f["severity"] == "CRITICAL" for f in findings)
        else ("WARNING" if findings else "NORMAL")
    )
    causes = []
    for f in findings:
        cause = (
            "冷却能力不足"
            if f["metric_name"] == "temperature"
            else (
                "轴承磨损或不对中"
                if f["metric_name"] == "vibration"
                else "负载或供电异常"
            )
        )
        causes.append(
            {
                "possible_cause": cause,
                "evidence": f,
                "steps": [
                    "核对传感器和接线",
                    "按停机安全规程检查对应部件",
                    "维修后采集新遥测验证",
                ],
            }
        )
    return {
        "health_score": health,
        "anomaly_index": round(100 * weighted / weights) if weights else None,
        "severity": severity,
        "penalties": penalties,
        "findings": findings,
        "suggested_causes": causes,
        "rule_version": RULE_VERSION,
    }
