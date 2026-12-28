from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from config import Config
from middleware.error_handler import register_error_handlers
from providers.db_provider import init_db
from routes.admin_routes import admin_bp
from routes.agile_routes import agile_bp
from routes.auth_routes import auth_bp
from routes.candidate_routes import candidate_bp
from routes.company_routes import company_bp
from routes.faculty_routes import faculty_bp


def create_app(database_url: str | None = None, *, start_scheduler: bool | None = None) -> Flask:
    """Flask application factory."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["JWT_SECRET_KEY"] = Config.JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = Config.JWT_ACCESS_TOKEN_EXPIRES
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH
    app.config["EXPIRED_JOB_SCORER_ENABLED"] = Config.EXPIRED_JOB_SCORER_ENABLED
    app.config["EXPIRED_JOB_SCORER_INTERVAL_SECONDS"] = Config.EXPIRED_JOB_SCORER_INTERVAL_SECONDS

    CORS(
        app,
        resources={r"/api/*": {"origins": Config.CORS_ORIGINS}},
        supports_credentials=True,
    )
    JWTManager(app)
    register_error_handlers(app)

    init_db(database_url or Config.DATABASE_URL)

    app.register_blueprint(auth_bp)
    app.register_blueprint(candidate_bp)
    app.register_blueprint(company_bp)
    app.register_blueprint(faculty_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(agile_bp)

    if start_scheduler is None:
        start_scheduler = Config.EXPIRED_JOB_SCORER_ENABLED
    if start_scheduler:
        from services.expired_job_scheduler import start_expired_job_scheduler

        start_expired_job_scheduler(app)

    @app.get("/health")
    @app.get("/api/health")
    def health():
        body = {"status": "ok", "service": "deterministic-resume-screener"}
        if Config.DEMO_MODE:
            from scripts.demo_data import DEMO_ACCOUNTS, DEMO_PASSWORD

            body["demo"] = {"accounts": DEMO_ACCOUNTS, "password": DEMO_PASSWORD}
        return jsonify(body), 200

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=Config.API_PORT, debug=Config.DEBUG, use_reloader=False)
