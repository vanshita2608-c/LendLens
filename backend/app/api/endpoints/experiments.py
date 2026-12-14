from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from math import ceil
from app.db.session import get_db
from app.models.experiment import Experiment
from app.schemas.experiment import ExperimentCreate, ExperimentUpdate, ExperimentResponse, SampleSizeRequest
from app.services.experiment_service import ExperimentService
from app.services.ab_stats import two_proportion_test, required_sample_size_per_arm

router = APIRouter()


def _to_response(exp: Experiment) -> ExperimentResponse:
    stats = two_proportion_test(
        exp.sample_size_control, exp.control_conversion_rate,
        exp.sample_size_treatment, exp.treatment_conversion_rate,
    )
    return ExperimentResponse(
        id=exp.id,
        experiment_name=exp.experiment_name,
        problem_statement=exp.problem_statement,
        hypothesis=exp.hypothesis,
        target_segment=exp.target_segment,
        primary_metric=exp.primary_metric,
        guardrail_metrics=exp.guardrail_metrics,
        reach_score=exp.reach_score,
        impact_score=exp.impact_score,
        confidence_score=exp.confidence_score,
        effort_score=exp.effort_score,
        rice_priority_score=exp.rice_priority_score,
        control_definition=exp.control_definition,
        treatment_definition=exp.treatment_definition,
        sample_size_control=exp.sample_size_control or 0,
        sample_size_treatment=exp.sample_size_treatment or 0,
        control_conversion_rate=exp.control_conversion_rate or 0.0,
        treatment_conversion_rate=exp.treatment_conversion_rate or 0.0,
        # Always report the derived values so legacy rows with typed-in numbers stay honest.
        observed_lift_pct=(stats["relative_lift_pct"] or 0.0) if stats else (exp.observed_lift_pct or 0.0),
        p_value=stats["p_value"] if stats else exp.p_value,
        experiment_status=exp.experiment_status,
        owner=exp.owner,
        decision_learnings=exp.decision_learnings,
        created_at=exp.created_at.isoformat() if exp.created_at else "",
        statistics=stats,
    )


@router.post("/sample-size", tags=["Product Experiments"])
def calculate_sample_size(payload: SampleSizeRequest):
    """
    Sample size per arm for a two-sided two-proportion test, plus estimated run time.
    """
    try:
        result = required_sample_size_per_arm(
            payload.baseline_rate_pct, payload.mde_relative_pct, payload.alpha, payload.power
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    if payload.weekly_traffic:
        result["estimated_duration_weeks"] = ceil(result["total_sample_size"] / payload.weekly_traffic)
    return result


@router.post("", response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED, tags=["Product Experiments"])
def create_experiment(payload: ExperimentCreate, db: Session = Depends(get_db)):
    """
    Creates a new product experiment with automatic RICE priority calculation.
    """
    return _to_response(ExperimentService.create_experiment(db, payload))


@router.get("", response_model=List[ExperimentResponse], tags=["Product Experiments"])
def list_experiments(
    status: Optional[str] = Query(None),
    sort_by: str = Query("rice", description="Sort by 'rice' or 'recent'"),
    db: Session = Depends(get_db)
):
    """
    Lists product opportunities and experiments sorted by RICE score or creation date.
    """
    return [_to_response(e) for e in ExperimentService.list_experiments(db=db, status=status, sort_by=sort_by)]


@router.get("/{experiment_id}", response_model=ExperimentResponse, tags=["Product Experiments"])
def get_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """
    Fetches details and computed A/B statistics for a single experiment.
    """
    exp = ExperimentService.get_experiment(db, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment {experiment_id} not found.")
    return _to_response(exp)


@router.patch("/{experiment_id}", response_model=ExperimentResponse, tags=["Product Experiments"])
def update_experiment(experiment_id: int, payload: ExperimentUpdate, db: Session = Depends(get_db)):
    """
    Updates experiment parameters, status, or raw results. Lift and p-value are recomputed server-side.
    """
    exp = ExperimentService.update_experiment(db, experiment_id, payload)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment {experiment_id} not found.")
    return _to_response(exp)


@router.delete("/{experiment_id}", tags=["Product Experiments"])
def delete_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """
    Deletes an experiment record from the database.
    """
    deleted = ExperimentService.delete_experiment(db, experiment_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment {experiment_id} not found.")
    return {"status": "deleted", "experiment_id": experiment_id}
