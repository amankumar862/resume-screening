from flask import Blueprint, g, jsonify, request

from middleware.auth_guard import require_auth
from schemas.auth_schema import ActivateAccountRequest, LoginRequest, RegisterRequest
from services.auth_service import (
    activate_bulk_account,
    get_current_user_details,
    login_user,
    register_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    payload = RegisterRequest.model_validate(request.get_json(silent=True) or {})
    result = register_user(payload)
    return jsonify(result), 201


@auth_bp.post("/login")
def login():
    payload = LoginRequest.model_validate(request.get_json(silent=True) or {})
    result = login_user(payload)
    return jsonify(result), 200


@auth_bp.post("/activate")
def activate():
    payload = ActivateAccountRequest.model_validate(request.get_json(silent=True) or {})
    result = activate_bulk_account(payload)
    return jsonify(result), 200


@auth_bp.get("/me")
@require_auth
def me():
    result = get_current_user_details(g.current_user_id)
    return jsonify(result), 200
