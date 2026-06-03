from flask import Flask
from flask_cors import CORS
from flask_swagger_ui import get_swaggerui_blueprint
from src.core.db import init_db
from src.api.routes.registry import registry_bp
from src.api.routes.queries import query_bp
from src.api.routes.commands import command_bp
from src.api.routes.ingestion import ingestion_bp

app = Flask(__name__)
CORS(app)

# Initialize Infrastructure Models
init_db()

SWAGGER_URL, API_URL = '/api/docs', '/static/swagger.yaml'
app.register_blueprint(get_swaggerui_blueprint(SWAGGER_URL, API_URL, config={'app_name': "Enterprise Data Lake API"}), url_prefix=SWAGGER_URL)

app.register_blueprint(registry_bp)
app.register_blueprint(query_bp)
app.register_blueprint(command_bp)
app.register_blueprint(ingestion_bp)

if __name__ == '__main__':
    app.run(debug=True, port=5000, host="0.0.0.0")