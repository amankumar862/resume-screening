from flask import Flask, jsonify
from pydantic import ValidationError as PydanticValidationError
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Base structured application error."""

    def __init__(self, message: str, status_code: int = 400, details: dict | list | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required", details: dict | None = None):
        super().__init__(message, status_code=401, details=details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions", details: dict | None = None):
        super().__init__(message, status_code=403, details=details)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: dict | None = None):
        super().__init__(message, status_code=404, details=details)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict", details: dict | None = None):
        super().__init__(message, status_code=409, details=details)


def register_error_handlers(app: Flask) -> None:
    """Register uniform JSON error handlers across the Flask application."""

    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        payload = {"error": err.message}
        if err.details is not None:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(PydanticValidationError)
    def handle_pydantic_error(err: PydanticValidationError):
        return jsonify({"error": "Validation failed", "details": err.errors(include_url=False, include_context=False, include_input=False)}), 422

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        return jsonify({"error": err.description or err.name}), err.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled error: %s", err)
        return jsonify({"error": "Internal server error"}), 500
