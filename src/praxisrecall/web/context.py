"""
Access of the web layer to the application services.

create_app() builds all services once and stores them in the Flask
application (composition root). Views fetch them with services().
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from flask import current_app

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.services.account_service import AccountService
from praxisrecall.services.audit_service import AuditService
from praxisrecall.services.backup_service import BackupService
from praxisrecall.services.calendar_service import CalendarService
from praxisrecall.services.export_service import ExportService
from praxisrecall.services.family_history_service import FamilyHistoryService
from praxisrecall.services.measure_service import MeasureService
from praxisrecall.services.patient_service import PatientService
from praxisrecall.services.recall_service import RecallService
from praxisrecall.services.recent_service import RecentService
from praxisrecall.services.record_history import HistoryService
from praxisrecall.services.record_service import RecordService
from praxisrecall.services.risk_factor_service import RiskFactorService
from praxisrecall.services.rule_service import RuleService
from praxisrecall.services.system_service import SystemService
from praxisrecall.services.user_admin_service import (
    UserAdministrationService,
)
from praxisrecall.services.vitals_service import VitalsService

#: Key under which the services are stored in Flask's extensions.
EXTENSION_KEY = "praxisrecall"


@dataclass(frozen=True)
class AppServices:
    """
    Services and infrastructure of one application instance.

    attributes:
    - settings: settings of the application
    - database: practice database
    - clock: function that returns the current time in UTC
    - system: service for technical information
    - accounts: service for user accounts and login
    - audit: service for the access protocol
    - users: service for the user administration
    - patients: service for patient master data and search
    - records: service for the registers of the medical record
    - vitals: service for vital signs
    - risks: service for the risk factors (US-24)
    - family: service for the family history (US-25)
    - measures: service for vaccinations and examinations
    - history: service for the change history of a record
    - export: service for the export of a record
    - calendar: service for office hours, appointments and calendar
    - recall: service for the overview of due measures
    - rules: service for the administration of recall rules
    - backups: service for data backup and restore (D14)
    - recent: service for recently used objects of the navigation
    """

    settings: Settings
    database: Database
    clock: Callable[[], datetime]
    system: SystemService
    accounts: AccountService
    audit: AuditService
    users: UserAdministrationService
    patients: PatientService
    records: RecordService
    vitals: VitalsService
    risks: RiskFactorService
    family: FamilyHistoryService
    measures: MeasureService
    history: HistoryService
    export: ExportService
    calendar: CalendarService
    recall: RecallService
    rules: RuleService
    backups: BackupService
    recent: RecentService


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
