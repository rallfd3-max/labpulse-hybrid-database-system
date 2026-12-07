from fastapi import APIRouter, Depends
from sqlalchemy import select
from .db import session
from .models import Equipment, Lab
from .security import current

router = APIRouter(prefix="/api/v1/catalog", tags=["Teaching catalog"])


@router.get("/metadata")
def metadata(u=Depends(current), db=Depends(session)):
    rows = db.execute(
        select(Equipment, Lab).join(Lab).where(Equipment.student_access == True)
    ).all()
    groups = {}
    for eq, lab in rows:
        g = groups.setdefault(
            eq.category, {"name": eq.category, "total": 0, "bookable": 0}
        )
        g["total"] += 1
        g["bookable"] += int(lab.is_active and eq.status in ("AVAILABLE", "IN_USE"))
    return {
        "total": len(rows),
        "bookable": sum(g["bookable"] for g in groups.values()),
        "laboratories": len({lab.id for eq, lab in rows}),
        "categories": sorted(groups.values(), key=lambda g: g["name"]),
        "source": "DEMO / SIMULATED teaching resources",
    }
