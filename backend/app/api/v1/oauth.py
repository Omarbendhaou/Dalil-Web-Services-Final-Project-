"""OAuth 2.0 & OIDC endpoints for Google and GitHub (Authorization Code + PKCE)."""

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.auth import _build_token_json
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.services.oauth import OAuthProvider, complete_oauth_callback, start_oauth_flow

router = APIRouter(prefix="/auth/oauth", tags=["Authentication"])


class OAuthCallbackPayload(BaseModel):
    """PKCE callback payload sent by the SPA after provider redirect."""

    code: str = Field(min_length=2, max_length=2000)
    state: str = Field(min_length=10, max_length=2000)
    redirect_uri: str = Field(min_length=10, max_length=500)


@router.get(
    "/{provider}/start",
    summary="Start Google or GitHub OAuth 2.0 Authorization Code + PKCE flow",
    dependencies=[Depends(rate_limit("auth_oauth", max_requests=20))],
)
def oauth_start(
    provider: OAuthProvider,
    redirect_uri: str = Query(min_length=10, max_length=500),
) -> JSONResponse:
    """Return authorization_url with state, nonce, and S256 PKCE code_challenge."""
    data = start_oauth_flow(provider, redirect_uri)
    return JSONResponse(status_code=status.HTTP_200_OK, content=data)


@router.post(
    "/{provider}/callback",
    summary="Exchange OAuth authorization code + PKCE verifier and issue Dalil tokens",
    dependencies=[Depends(rate_limit("auth_oauth", max_requests=20))],
)
async def oauth_callback(
    provider: OAuthProvider,
    payload: OAuthCallbackPayload,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Verify state, PKCE code_verifier, ID token/email, and issue Dalil session."""
    user = await complete_oauth_callback(
        provider=provider,
        code=payload.code,
        state=payload.state,
        redirect_uri=payload.redirect_uri,
        db=db,
    )
    return _build_token_json(user, status_code=status.HTTP_200_OK)
