"""
Access of the web layer to the application services.

create_app() builds all services once and stores them in the Flask
application (composition root). Views fetch them with services().
"""

from dataclasses import dataclass

from flask import current_app

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.services.system_service import SystemService

#: Key under which the services are stored in Flask's extensions.
EXTENSION_KEY = "praxisrecall"


@dataclass(frozen=True)
class AppServices:
    """
    Services and infrastructure of one application instance.

    attributes:
    - settings: settings of the application
    - database: practice database
    - system: service for technical information
    """

    settings: Settings
    database: Database
    system: SystemService


def services() -> AppServices:
    """
    Return the services of the current Flask application.

    input arguments:
    - none
    dependencies:
    - flask.current_app (requires an application context)
    output arguments:
    The services of the running application (AppServices)
    """
    return current_app.extensions[EXTENSION_KEY]
