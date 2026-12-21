from fastapi import HTTPException, Request, status

from app.storage import connection, now_iso, token_hash

COOKIE_NAME = "hirelens_session"


def current_recruiter(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    with connection() as conn:
        row = conn.execute(
            "SELECT r.id, r.username FROM sessions s JOIN recruiters r ON r.id=s.recruiter_id "
            "WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash(token), now_iso()),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your session expired. Sign in again.")
    return dict(row)
