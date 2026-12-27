import os
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWKClientConnectionError

ISSUER = os.environ["KEYCLOAK_ISSUER"]
keys = jwt.PyJWKClient(os.environ["KEYCLOAK_JWKS_URL"], timeout=5)
bearer = HTTPBearer(auto_error=False)


def current_subject(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> UUID:
    unauthorized = HTTPException(
        status_code=401,
        detail="Войдите в приложение",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    token = credentials.credentials
    try:
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience="reports-api",
            options={"require": ["exp", "sub"]},
        )
        if claims.get("typ") != "Bearer":
            raise unauthorized
        subject = UUID(claims["sub"])
    
    except PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Keycloak временно недоступен") from exc
    
    except (jwt.PyJWTError, ValueError) as exc:
        raise unauthorized from exc

    realm_access = claims.get("realm_access")
    roles = realm_access.get("roles") if isinstance(realm_access, dict) else None
    
    if not isinstance(roles, list) or "prothetic_user" not in roles:
        raise HTTPException(403, "Для получения отчёта нужна роль пилота")
    return subject
