from zoneinfo import ZoneInfo
from fastapi import HTTPException
from .models import Lab, now
from .services import get


def validate_booking(db, eq, body, user):
    if user.role == "TECHNICIAN":
        raise HTTPException(403, "维修人员不可提交设备预约")
    if user.role == "STUDENT" and not eq.student_access:
        raise HTTPException(403, "该设备未向学生开放")
    if eq.status not in ("AVAILABLE", "IN_USE"):
        raise HTTPException(409, "设备当前不可预约，请选择可预约设备")
    if body.start_at < now():
        raise HTTPException(422, "预约开始时间必须晚于当前时间")
    lab = get(db, Lab, eq.lab_id)
    if not lab.is_active:
        raise HTTPException(409, "实验室已停用，无法预约")
    hours = lab.opening_hours
    tz = ZoneInfo(hours.get("timezone", "Asia/Shanghai"))
    start = body.start_at.astimezone(tz)
    end = body.end_at.astimezone(tz)
    if (
        start.date() != end.date()
        or start.strftime("%H:%M") < hours["start"]
        or end.strftime("%H:%M") > hours["end"]
    ):
        raise HTTPException(
            422,
            f"预约须在实验室开放时段 {hours['start']}–{hours['end']} 内，且不能跨日",
        )
