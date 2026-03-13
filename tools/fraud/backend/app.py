from flask import Flask, jsonify
from flask_cors import CORS
from config import PORT
from utils import make_err

def create_app():
    app = Flask(__name__)
    CORS(app)

    from blueprints.reports import reports_bp
    from blueprints.logic import logic_bp
    from blueprints.classify import classify_bp
    from blueprints.stats import stats_bp

    app.register_blueprint(reports_bp, url_prefix="/api/v1/fraud")
    app.register_blueprint(logic_bp,   url_prefix="/api/v1/fraud")
    app.register_blueprint(classify_bp, url_prefix="/api/v1/fraud")
    app.register_blueprint(stats_bp,   url_prefix="/api/v1/fraud")

    @app.errorhandler(404)
    def not_found(e):
        return jsonify(make_err(40401, "resource not found")), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify(make_err(50001, str(e))), 500

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=PORT, debug=True)
