from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.schemas.scheme import SchemeResponse, EligibilityResult
from app.models.scheme import Scheme
from app.models.user import User
from app.api.auth import get_current_user
from app.agents.eligibility_agent import EligibilityAgent

router = APIRouter()
eligibility_agent = EligibilityAgent()


@router.get("/", response_model=List[SchemeResponse])
async def get_schemes(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all available schemes.
    """
    schemes = db.query(Scheme).filter(
        Scheme.is_active == 1
    ).offset(skip).limit(limit).all()
    
    return [SchemeResponse.model_validate(scheme) for scheme in schemes]


@router.get("/{scheme_id}", response_model=SchemeResponse)
async def get_scheme(
    scheme_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific scheme by ID.
    """
    scheme = db.query(Scheme).filter(
        Scheme.id == scheme_id,
        Scheme.is_active == 1
    ).first()
    
    if not scheme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scheme not found"
        )
    
    return SchemeResponse.model_validate(scheme)


@router.post("/check-eligibility", response_model=List[EligibilityResult])
async def check_eligibility(
    user_profile: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Check eligibility for all schemes.
    """

    user_profile["user_id"] = current_user.id

    result = eligibility_agent.execute_action(
        "match_schemes",
        db=db,
        user_profile=user_profile
    )

    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result["error"]
        )

    matched = result["data"]["matched_schemes"]

    response = []

    for item in matched:

        scheme = item["scheme"]
        eligibility = item["eligibility"]

        response.append(
            EligibilityResult(
                scheme_id=scheme.id,
                scheme_name=scheme.scheme_name,
                is_eligible=eligibility["is_eligible"],
                eligibility_score=eligibility["score"],
                missing_documents=eligibility["missing_documents"],
                reasons=eligibility["reasons"]
            )
        )

    return response