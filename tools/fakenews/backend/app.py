from flask import Flask, jsonify
from flask_cors import CORS
from config import PORT
from utils import make_err


def create_app():
    app = Flask(__name__)
    CORS(app)

    # 在应用创建时获取db实例，测试时可通过patch db.get_db来注入mock
    import db as _db
    app.extensions["db"] = _db.get_db()

    from blueprints.detect import detect_bp
    from blueprints.tasks import tasks_bp
    from blueprints.results import results_bp
    from blueprints.history import history_bp
    from blueprints.stats import stats_bp

    app.register_blueprint(detect_bp,  url_prefix="/api/v1/fakenews")
    app.register_blueprint(tasks_bp,   url_prefix="/api/v1/fakenews")
    app.register_blueprint(results_bp, url_prefix="/api/v1/fakenews")
    app.register_blueprint(history_bp, url_prefix="/api/v1/fakenews")
    app.register_blueprint(stats_bp,   url_prefix="/api/v1/fakenews")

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
