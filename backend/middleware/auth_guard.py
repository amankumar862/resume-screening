from functools import wraps
from flask import g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from middleware.error_handler import ForbiddenError, UnauthorizedError
from models.user import User
from providers.db_provider import get_session


def require_auth(fn):
    """Verify JWT token and load active user into flask.g.current_user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        identity = get_jwt_identity()
        try:
            user_id = int(identity)
        except (TypeError, ValueError):
            raise UnauthorizedError("Invalid authentication token")

        with get_session() as session:
            user = session.get(User, user_id)
            if not user or not user.is_active:
                raise UnauthorizedError("Account is inactive or no longer exists")
            if user.is_banned:
                reason = f": {user.ban_reason}" if user.ban_reason else ""
                raise UnauthorizedError(f"Account has been banned by administrator{reason}")
            g.current_user_id = user.id
            g.current_user_role = user.role
            g.current_user_email = user.email
        return fn(*args, **kwargs)

    return wrapper


def require_role(*allowed_roles: str):
    """Enforce JWT auth and restrict access to specified roles."""

    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            role = getattr(g, "current_user_role", None)
            if role not in allowed_roles:
                raise ForbiddenError(f"Role '{role}' is not authorized for this action")
            return fn(*args, **kwargs)

        return wrapper

    return decorator
