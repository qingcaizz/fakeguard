from flask import Flask, jsonify
from flask_cors import CORS
from config import FRONTEND_ORIGIN, PORT
from utils import make_err

def create_app():
    app = Flask(__name__)
    CORS(app, origins=FRONTEND_ORIGIN)

    from blueprints.data import data_bp
    from blueprints.posts import posts_bp
    from blueprints.results import results_bp
    from blueprints.analysis import analysis_bp

    app.register_blueprint(data_bp,     url_prefix="/api/v1/rumor")
    app.register_blueprint(posts_bp,    url_prefix="/api/v1/rumor")
    app.register_blueprint(results_bp,  url_prefix="/api/v1/rumor")
    app.register_blueprint(analysis_bp, url_prefix="/api/v1/rumor")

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
