"""
Web layer of PraxisRecall (presentation).

The application factory create_app() builds the services, registers
views, templates and security settings and returns the Flask
application that the server runs.
"""

from collections.abc import Callable
from datetime import datetime

from flask import Flask

from praxisrecall.config import Settings, load_or_create_secret_key
from praxisrecall.domain.clock import utc_now
from praxisrecall.domain.permissions import Permission
from praxisrecall.persistence.database import Database
from praxisrecall.services.account_service import AccountService
from praxisrecall.services.audit_service import AuditService
from praxisrecall.services.calendar_service import CalendarService
from praxisrecall.services.export_service import ExportService
from praxisrecall.services.measure_service import MeasureService
from praxisrecall.services.patient_service import PatientService
from praxisrecall.services.recall_service import RecallService
from praxisrecall.services.record_history import HistoryService
from praxisrecall.services.record_service import RecordService
from praxisrecall.services.rule_service import RuleService
from praxisrecall.services.system_service import SystemService
from praxisrecall.services.user_admin_service import (
    UserAdministrationService,
)
from praxisrecall.services.vitals_service import VitalsService
from praxisrecall.web import (
    admin,
    auth,
    calendar,
    due,
    history,
    measures,
    patients,
    record,
    rules,
    views,
    vitals,
)
from praxisrecall.web.access import can, register_access
from praxisrecall.web.context import EXTENSION_KEY, AppServices
from praxisrecall.web.csrf import register_csrf
from praxisrecall.web.errors import register_error_handlers
from praxisrecall.web.filters import register_filters
from praxisrecall.web.navigation import register_navigation
from praxisrecall.web.security import register_security


def create_app(
    settings: Settings | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> Flask:
    """
    Create and configure the Flask application (application factory).

    Creates missing directories and tables, counts the start of the
    application and creates the test accounts and the standard recall
    rules on the first start.

    input arguments:
    - settings: settings to use; read from the environment if None
    - clock: function that returns the current time in UTC
    dependencies:
    - Database, services, registration functions of the web layer
    output arguments:
    The configured Flask application
    """
    settings = settings or Settings.from_environment()
    settings.ensure_directories()
    database = Database(settings.database_path)
    database.create_schema()
    system = SystemService(database, settings, clock)
    system.register_start()
    accounts = AccountService(database, clock)
    accounts.ensure_test_accounts()
    rule_service = RuleService(database, clock)
    rule_service.ensure_standard_rules()

    app = Flask(__name__)
    app.config["SECRET_KEY"] = load_or_create_secret_key(
        settings.secret_key_path
    )
    app.config["SESSION_COOKIE_NAME"] = "praxisrecall_session"
    app.extensions[EXTENSION_KEY] = AppServices(
        settings=settings,
        database=database,
        clock=clock,
        system=system,
        accounts=accounts,
        audit=AuditService(database, clock),
        users=UserAdministrationService(database, clock),
        patients=PatientService(database, clock),
        records=RecordService(database, clock),
        vitals=VitalsService(database, clock),
        measures=MeasureService(database, clock),
        history=HistoryService(database, clock),
        export=ExportService(database, clock),
        calendar=CalendarService(database, clock),
        recall=RecallService(database, clock),
        rules=rule_service,
    )
    register_security(app)
    register_csrf(app)
    register_access(app)
    register_navigation(app)
    register_filters(app)
    register_error_handlers(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(views.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(patients.bp)
    app.register_blueprint(record.bp)
    app.register_blueprint(vitals.bp)
    app.register_blueprint(measures.bp)
    app.register_blueprint(history.bp)
    app.register_blueprint(calendar.bp)
    app.register_blueprint(calendar.register_bp)
    app.register_blueprint(due.bp)
    app.register_blueprint(rules.bp)
    app.add_template_global(can, "can")
    app.add_template_global(Permission, "Permission")
    return app
