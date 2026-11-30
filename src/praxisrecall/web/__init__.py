"""
Web layer of PraxisRecall (presentation).

The application factory create_app() builds the services, registers
views, templates and security settings and returns the Flask
application that the server runs.
"""

from flask import Flask

from praxisrecall.config import Settings, load_or_create_secret_key
from praxisrecall.persistence.database import Database
from praxisrecall.services.system_service import SystemService
from praxisrecall.web import views
from praxisrecall.web.context import EXTENSION_KEY, AppServices
from praxisrecall.web.errors import register_error_handlers
from praxisrecall.web.filters import register_filters
from praxisrecall.web.security import register_security


def create_app(settings: Settings | None = None) -> Flask:
    """
    Create and configure the Flask application (application factory).

    Creates missing directories and tables and counts the start of the
    application.

    input arguments:
    - settings: settings to use; read from the environment if None
    dependencies:
    - Database, SystemService, register_security, register_filters,
      register_error_handlers, views
    output arguments:
    The configured Flask application
    """
    settings = settings or Settings.from_environment()
    settings.ensure_directories()
    database = Database(settings.database_path)
    database.create_schema()
    system = SystemService(database, settings)
    system.register_start()

    app = Flask(__name__)
    app.config["SECRET_KEY"] = load_or_create_secret_key(
        settings.secret_key_path
    )
    app.extensions[EXTENSION_KEY] = AppServices(
        settings=settings, database=database, system=system
    )
    register_security(app)
    register_filters(app)
    register_error_handlers(app)
    app.register_blueprint(views.bp)
    return app
