"""
Vaccinations and preventive examinations of the medical record.

Implements US-10 and US-11 with dialog D05. Both kinds are performed
measures with a measure code that links them to the recall rules. The
recall check after saving (GR-12) follows with the recall engine
(US-14).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import ValidationError
from praxisrecall.domain.measures import (
    check_exam,
    check_vaccination,
    measure_label,
    suggestions,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    PreventiveExam,
    UserAccount,
    Vaccination,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.record_base import (
    RecordServiceBase,
    Register,
    snapshot,
)
from praxisrecall.services.rule_service import rule_measure_names

#: Kinds of entries in the change history.
ENTITY_VACCINATION = "vaccination"
ENTITY_EXAM = "exam"


@dataclass(frozen=True)
class VaccinationView:
    """
    Vaccination as shown in the record (US-10).

    attributes:
    - id, measure_code, performed_on, vaccine, batch_number,
      vaccinated_by_id, external_source: stored values
    - measure_name: German name of the measure
    - responsible: responsible doctor or external place
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measure_code: str
    measure_name: str
    performed_on: date
    vaccine: str
    batch_number: str | None
    vaccinated_by_id: int | None
    external_source: str | None
    responsible: str
    version: int


@dataclass(frozen=True)
class ExamView:
    """
    Examination as shown in the record (US-11).

    attributes:
    - id, measure_code, performed_on, result: stored values
    - measure_name: German name of the measure
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measure_code: str
    measure_name: str
    performed_on: date
    result: str
    version: int


def vaccination_view(
    entry: Vaccination, names: Mapping[str, str] | None = None
) -> VaccinationView:
    """
    Convert a stored vaccination into its view.

    input arguments:
    - entry: stored vaccination with vaccinating person
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - measure_label
    output arguments:
    View of the vaccination (VaccinationView)
    """
    if entry.vaccinated_by is not None:
        responsible = entry.vaccinated_by.display_name
    else:
        responsible = f"extern: {entry.external_source}"
    return VaccinationView(
        id=entry.id,
        measure_code=entry.measure_code,
        measure_name=measure_label(entry.measure_code, names),
        performed_on=entry.performed_on,
        vaccine=entry.vaccine,
        batch_number=entry.batch_number,
        vaccinated_by_id=entry.vaccinated_by_id,
        external_source=entry.external_source,
        responsible=responsible,
        version=entry.version,
    )


def exam_view(
    entry: PreventiveExam, names: Mapping[str, str] | None = None
) -> ExamView:
    """
    Convert a stored examination into its view.

    input arguments:
    - entry: stored examination
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - measure_label
    output arguments:
    View of the examination (ExamView)
    """
    return ExamView(
        id=entry.id,
        measure_code=entry.measure_code,
        measure_name=measure_label(entry.measure_code, names),
        performed_on=entry.performed_on,
        result=entry.result,
        version=entry.version,
    )


def _newest_first(views: list) -> list:
    """
    Order measures by day, the latest first.

    input arguments:
    - views: views of vaccinations or examinations
    dependencies:
    - none
    output arguments:
    Ordered views (list)
    """
    return sorted(
        views, key=lambda view: (view.performed_on, view.id), reverse=True
    )


class MeasureService(RecordServiceBase):
    """Use cases of the registers of vaccinations and examinations."""

    def vaccinations(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of vaccinations (US-10).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, vaccination_view, rule_measure_names
        output arguments:
        Register with all vaccinations, newest first; raises
        NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.VIEWED_VACCINATIONS,
            )
            names = rule_measure_names(uow.session)
            return Register(
                header=self._header(patient),
                current=_newest_first(
                    [
                        vaccination_view(entry, names)
                        for entry in patient.vaccinations
                    ]
                ),
                earlier=[],
            )

    def exams(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of examinations (US-11).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, exam_view, rule_measure_names
        output arguments:
        Register with all examinations, newest first; raises
        NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_EXAMS
            )
            names = rule_measure_names(uow.session)
            return Register(
                header=self._header(patient),
                current=_newest_first(
                    [exam_view(entry, names) for entry in patient.exams]
                ),
                earlier=[],
            )

    def code_suggestions(self, vaccination: bool) -> list[tuple[str, str]]:
        """
        List the measure codes offered in the forms (Ä-09, Ä-27).

        input arguments:
        - vaccination: True for vaccinations, False for examinations
        dependencies:
        - rule_measure_names, suggestions
        output arguments:
        Standard measures and codes of active recall rules with their
        names (list of pairs)
        """
        with self._database.unit_of_work() as uow:
            names = rule_measure_names(uow.session, active_only=True)
        return suggestions(vaccination, names)

    def responsible_doctors(self) -> list[tuple[int, str]]:
        """
        List the doctors who may be responsible for a vaccination.

        Medical assistants may give a vaccination on medical order; the
        responsibility and the confirmation stay with a doctor
        (§ 22 IfSG, AE-24).

        input arguments:
        - none
        dependencies:
        - _doctors
        output arguments:
        Pairs of primary key and name of active doctors, ordered by
        name (list)
        """
        with self._database.unit_of_work() as uow:
            return self._doctors(uow.session)

    @staticmethod
    def _doctors(session) -> list[tuple[int, str]]:
        """
        Query the active doctors.

        input arguments:
        - session: session of the running unit of work
        dependencies:
        - none
        output arguments:
        Pairs of primary key and name (list)
        """
        rows = session.execute(
            select(UserAccount.id, UserAccount.display_name)
            .where(
                UserAccount.active.is_(True),
                UserAccount.role == Role.DOCTOR,
            )
            .order_by(UserAccount.display_name)
        )
        return [(row.id, row.display_name) for row in rows]

    def vaccination(self, patient_id: int, entry_id: int) -> VaccinationView:
        """
        Load one vaccination for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the vaccination
        dependencies:
        - _entry, rule_measure_names
        output arguments:
        View of the vaccination; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return vaccination_view(
                self._entry(uow.session, Vaccination, patient_id, entry_id),
                rule_measure_names(uow.session),
            )

    def exam(self, patient_id: int, entry_id: int) -> ExamView:
        """
        Load one examination for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the examination
        dependencies:
        - _entry, rule_measure_names
        output arguments:
        View of the examination; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return exam_view(
                self._entry(uow.session, PreventiveExam, patient_id, entry_id),
                rule_measure_names(uow.session),
            )

    def _checked_vaccination(self, session, entered, keep_id=None):
        """
        Check a vaccination against the responsible doctors (AE-24).

        input arguments:
        - session: session of the running unit of work
        - entered: form values of the vaccination
        - keep_id: responsible doctor of the stored vaccination, who stays
          valid if the account is no longer active, or None
        dependencies:
        - check_vaccination, _doctors
        output arguments:
        Checked data; raises ValidationError
        """
        doctors = {key for key, _ in self._doctors(session)}
        if keep_id is not None:
            kept = session.get(UserAccount, keep_id)
            if kept is not None and kept.role is Role.DOCTOR:
                doctors.add(keep_id)
        data, errors = check_vaccination(entered, self.today(), doctors)
        if errors:
            raise ValidationError(errors)
        return data

    def create_vaccination(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Document a vaccination (US-10, GR-12, GR-32).

        input arguments:
        - user_id: person documenting the vaccination
        - patient_id: primary key of the patient
        - entered: form values of the vaccination
        dependencies:
        - _checked_vaccination, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            data = self._checked_vaccination(uow.session, entered)
            entry = Vaccination(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_VACCINATION, entry, None)

    def update_vaccination(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a vaccination (GR-07, GR-08).

        input arguments:
        - user_id: person correcting the vaccination
        - patient_id: primary key of the patient
        - entry_id: primary key of the vaccination
        - expected_version: version the form was opened with
        - entered: form values of the vaccination
        dependencies:
        - ensure_version, _checked_vaccination, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Vaccination, patient_id, entry_id)
            ensure_version(entry, expected_version)
            data = self._checked_vaccination(
                uow.session, entered, entry.vaccinated_by_id
            )
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_VACCINATION, entry, before
                )

    def create_exam(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Document a preventive or follow-up examination (US-11, GR-12).

        input arguments:
        - user_id: doctor documenting the examination
        - patient_id: primary key of the patient
        - entered: form values of the examination
        dependencies:
        - check_exam, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        data, errors = check_exam(entered, self.today())
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            if errors:
                raise ValidationError(errors)
            entry = PreventiveExam(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_EXAM, entry, None)

    def update_exam(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct an examination (GR-07, GR-08).

        input arguments:
        - user_id: doctor correcting the examination
        - patient_id: primary key of the patient
        - entry_id: primary key of the examination
        - expected_version: version the form was opened with
        - entered: form values of the examination
        dependencies:
        - ensure_version, check_exam, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        data, errors = check_exam(entered, self.today())
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(
                uow.session, PreventiveExam, patient_id, entry_id
            )
            ensure_version(entry, expected_version)
            if errors:
                raise ValidationError(errors)
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(uow.session, user_id, ENTITY_EXAM, entry, before)
