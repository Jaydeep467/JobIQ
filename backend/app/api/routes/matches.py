from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.match_history import MatchHistory
from app.models.user import User
from app.schemas.match_history import MatchHistoryResponse

router = APIRouter(prefix="/matches", tags=["matches"])

@router.get("/", response_model=list[MatchHistoryResponse])
def get_match_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    matches = (
        db.query(MatchHistory)
        .filter(MatchHistory.user_id == current_user.id)
        .order_by(MatchHistory.created_at.desc())
        .all()
    )

    return matches