"""Explicit, idempotent DEMO teaching resources; does not overwrite user assets."""

import math
from copy import deepcopy
from datetime import timedelta
from sqlalchemy import select
from pymongo import UpdateOne
from .db import Session, mongo, mongo_indexes, invalidate
from .models import Equipment, Lab, Reservation, User, now
from .rules import DEFAULT_SENSORS, evaluate

CATALOG = [
    (
        "FDM 双喷头 3D 打印机",
        "增材制造",
        350,
        "PLA / PETG 双材料成型；机械设计、产品原型课程",
    ),
    ("高速 FDM 3D 打印机", "增材制造", 400, "快速原型制作；开放创客项目与课程设计"),
    (
        "大尺寸 FDM 3D 打印机",
        "增材制造",
        800,
        "大尺寸结构件与装配模型；打印前确认模型尺寸",
    ),
    (
        "光固化树脂 3D 打印机",
        "增材制造",
        200,
        "精细模型与工业设计；按实验室规范进行清洗固化",
    ),
    ("桌面 SLS 教学打印系统", "增材制造", 1800, "粉末成型工艺教学；教师指导下操作"),
    ("3D 打印清洗固化工作站", "增材制造", 150, "光固化后处理与材料实验"),
    (
        "教学数控车床 CNC-210",
        "数控加工",
        2200,
        "轴类零件编程与加工；教师指导、完成机床操作培训后使用",
    ),
    ("精密台式车床", "数控加工", 750, "金工实习、车削基础；教师现场指导"),
    ("三轴数控铣床", "数控加工", 3000, "铣削路径与夹具设计；CAM / CNC 课程"),
    (
        "五轴联动教学加工中心",
        "数控加工",
        5500,
        "复杂曲面与多轴联动教学；由指导教师安排操作",
    ),
    (
        "桌面 CNC 雕刻机",
        "数控加工",
        800,
        "木材、塑料模型加工与数字制造；按材料清单操作",
    ),
    (
        "数控激光切割机",
        "激光与制作",
        1500,
        "二维轮廓切割与结构模型制作；教师确认加工材料",
    ),
    (
        "光纤激光打标机",
        "激光与制作",
        600,
        "产品标识与工艺参数实验；遵守实验室封闭运行规范",
    ),
    ("小型真空热成型机", "激光与制作", 1200, "包装、外壳与工业设计模型制作"),
    ("数字存储示波器", "电子与嵌入式", 80, "模拟/数字电路测量；电子技术与嵌入式课程"),
    ("多通道逻辑分析仪", "电子与嵌入式", 25, "I²C / SPI / UART 总线分析与调试"),
    ("可编程直流电源", "电子与嵌入式", 350, "限流供电与电路实验；按电路额定参数设置"),
    ("电子负载测试仪", "电子与嵌入式", 300, "电源特性、效率与放电曲线实验"),
    ("PCB 教学制板机", "电子与嵌入式", 500, "电路板原型制作与电子系统课程设计"),
    ("热风返修与焊接工作站", "电子与嵌入式", 700, "电子装配、焊接和返修练习；教师指导"),
    ("结构光三维扫描仪", "测量与检测", 60, "逆向工程、尺寸采集与三维模型重建"),
    ("数字显微镜", "测量与检测", 35, "焊点、材料表面与微小零件观察"),
    ("影像尺寸测量仪", "测量与检测", 200, "二维尺寸与公差检测；精密测量课程"),
    (
        "材料拉伸教学试验机",
        "测量与检测",
        1000,
        "材料力学性能测试；按夹具及载荷规范操作",
    ),
    (
        "六轴协作教学机器人",
        "机器人与自动化",
        600,
        "轨迹规划、视觉抓取与自动化实训；教师指导",
    ),
    (
        "PLC 自动化实训台",
        "机器人与自动化",
        450,
        "梯形图、传感器与执行器控制；自动化基础课程",
    ),
    ("机器视觉检测工作站", "机器人与自动化", 300, "图像采集、定位和质量检测教学"),
    (
        "移动机器人开发平台",
        "机器人与自动化",
        120,
        "定位、导航与路径规划；机器人课程项目",
    ),
]


def seed_catalog(include_history=True):
    mongo_indexes()
    created = 0
    reservations = 0
    with Session() as db:
        lab_map = {}
        for category in {c[1] for c in CATALOG}:
            name = category + "教学中心"
            lab = db.scalar(select(Lab).where(Lab.name == name))
            if not lab:
                lab = Lab(
                    name=name,
                    building="工程训练楼",
                    room=f"E-{len(lab_map) + 201}",
                    description="DEMO · 面向学生的共享实践空间",
                )
                db.add(lab)
                db.flush()
            lab_map[category] = lab
        student = db.scalar(select(User).where(User.username == "student"))
        if not student:
            raise RuntimeError("Run base seed before catalog seed")
        base = now().replace(second=0, microsecond=0)
        writes = []
        for i, (name, category, power, notes) in enumerate(CATALOG):
            code = f"EDU-{i + 1:04}"
            eq = db.scalar(select(Equipment).where(Equipment.asset_code == code))
            if not eq:
                sensors = deepcopy(DEFAULT_SENSORS)
                for s in sensors:
                    if s["metric"] == "power":
                        s.update(
                            baseline=power * 0.5,
                            warning_threshold=power * 0.9,
                            critical_threshold=power * 1.2,
                        )
                eq = Equipment(
                    asset_code=code,
                    name=name,
                    category=category,
                    lab_id=lab_map[category].id,
                    model=f"TEACH-{i + 101}",
                    manufacturer="DEMO 教学资源",
                    serial_number=f"DEMO-EDU-{i + 1:04}",
                    rated_power=power,
                    student_access=True,
                    usage_notes=notes
                    + "。目录与遥测均为教学模拟，预约按管理员审批执行。",
                    threshold_config={"sensors": sensors},
                )
                db.add(eq)
                db.flush()
                created += 1
            mongo.equipment_profiles.update_one(
                {"equipment_id": eq.id},
                {
                    "$setOnInsert": {
                        "equipment_id": eq.id,
                        "sensors": eq.threshold_config.get("sensors", DEFAULT_SENSORS),
                        "simulator_mode": "normal",
                        "source": "SIMULATED",
                    }
                },
                upsert=True,
            )
            if include_history:
                for j in range(8):
                    day = (base - timedelta(days=2 + j * 3)).astimezone(
                        __import__("zoneinfo").ZoneInfo("Asia/Shanghai")
                    )
                    start = day.replace(
                        hour=9 + (i % 3) * 2, minute=0, second=0, microsecond=0
                    )
                    end = start + timedelta(hours=1 + (j % 2))
                    key = f"demo-catalog:{code}:{j}"
                    if not db.scalar(
                        select(Reservation.id).where(
                            Reservation.user_id == student.id,
                            Reservation.idempotency_key == key,
                        )
                    ):
                        db.add(
                            Reservation(
                                equipment_id=eq.id,
                                user_id=student.id,
                                start_at=start,
                                end_at=end,
                                purpose=f"DEMO 教学样本 · {category}课程实训",
                                status="COMPLETED",
                                idempotency_key=key,
                                source="DEMO",
                                created_at=start - timedelta(days=1),
                            )
                        )
                        reservations += 1
                for j in range(96):
                    p = {
                        "event_id": f"catalog-v2:{code}:{j}",
                        "equipment_id": eq.id,
                        "timestamp": base - timedelta(minutes=15 * (95 - j)),
                        "temperature": round(42 + 4 * math.sin(j / 8 + i), 2),
                        "power": round(power * (0.45 + 0.08 * math.sin(j / 11)), 2),
                        "vibration": round(0.8 + 0.2 * math.sin(j / 5), 3),
                        "runtime_hours": 50 + j * 0.25,
                        "source": "SIMULATED",
                        "sensor_readings": [
                            {
                                "sensor_code": code_,
                                "component": component,
                                "metric": "vibration",
                                "value": round(0.7 + 0.15 * math.sin(j / 6 + n), 3),
                                "unit": "mm/s",
                            }
                            for n, (code_, component) in enumerate(
                                [
                                    ("motor", "Motor Drive"),
                                    ("gear_high", "Gearbox High Speed Shaft"),
                                    ("gear_low", "Gearbox Low Speed Shaft"),
                                ]
                            )
                        ],
                    }
                    result = evaluate(p, power, eq.threshold_config)
                    writes.append(
                        UpdateOne(
                            {"event_id": p["event_id"]},
                            {
                                "$setOnInsert": {
                                    **p,
                                    **result,
                                    "ingested_at": base,
                                    "processing_status": "COMPLETE",
                                }
                            },
                            upsert=True,
                        )
                    )
                    if j == 95 and not eq.last_telemetry_at:
                        eq.last_telemetry_at = base
                        eq.health_score = result["health_score"]
        # Preserve test assets and history for administrators, remove clutter from student discovery.
        for eq in db.scalars(
            select(Equipment).where(
                Equipment.asset_code.like("E2E-%") | Equipment.asset_code.like("UI-%")
            )
        ):
            eq.student_access = False
        db.commit()
        if writes:
            mongo.telemetry_events.bulk_write(writes, ordered=False)
        invalidate()
        print(
            f"DEMO catalog: {len(CATALOG)} resource definitions; added={created}; DEMO history added={reservations}; SIMULATED samples={len(writes)}"
        )


if __name__ == "__main__":
    seed_catalog()
