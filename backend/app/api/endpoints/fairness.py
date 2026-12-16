from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.analytics.fairness_service import FairnessService

router = APIRouter()


@router.get("", tags=["Fairness"])
def get_fairness_report(
    dimension: str = Query("customer_segment", description="customer_segment, income_band or acquisition_channel"),
    threshold: Optional[float] = Query(None, gt=0, lt=1, description="Model probability of default at or above which a borrower is flagged high risk. Defaults to the model's own cutoff."),
    db: Session = Depends(get_db),
):
    """
    Fairness audit by group: approval parity (adverse impact ratio), pricing, and
    credit-model error rates and calibration on loans with known outcomes.
    """
    try:
        return FairnessService.get_report(db, dimension=dimension, threshold=threshold)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
