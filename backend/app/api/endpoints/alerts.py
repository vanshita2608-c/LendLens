from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.analytics.alert_service import AlertService

router = APIRouter()


@router.get("", tags=["Alerts"])
def get_alerts(db: Session = Depends(get_db)):
    """
    Live, threshold-based alerts computed from portfolio, funnel, channel, experiment and scenario data.
    """
    return AlertService.get_alerts(db)
