import logging
import os
from flask import Flask, jsonify
from dotenv import load_dotenv
from app.database import init_db
from app.routes.coding import coding_bp

load_dotenv()


def create_app(test_config: dict = None) -> Flask:
    app = Flask(__name__)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "changeme")

    if test_config:
        app.config.update(test_config)

    init_db()

    from app.routes.patients import patients_bp
    from app.routes.practitioners import practitioners_bp
    from app.routes.appointments import appointments_bp
    from app.routes.availability import availability_bp
    from app.routes.triage import triage_bp
    from app.routes.auth import auth_bp
    from app.routes.coding import coding_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(patients_bp)
    app.register_blueprint(practitioners_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(availability_bp)
    app.register_blueprint(triage_bp)
    app.register_blueprint(coding_bp)

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Endpoint not found"}), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(500)
    def internal_error(err):
        return jsonify({"error": "Internal server error", "detail": str(err)}), 500

    return app