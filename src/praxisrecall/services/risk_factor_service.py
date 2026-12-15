"""
Risk factors of the medical record (US-24, D04, D05, Ä-37).

Doctors and medical assistants record smoking and alcohol with the
beginning since which an amount applies (table 7). Course, current
state and pack years are derived when reading (GR-38, GR-39). The
register "Anamnese" shows them together with the family history
(US-25).
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import ValidationError
from praxisrecall.domain.risk_factors import (
    Period,
    RiskKind,
    check_risk_factor,
    course,
    pack_years,
    status_text,
)
from praxisrecall.persistence.models import Patient, RiskFactor
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.family_history_service import (
    FamilyHistory,
    family_history,
)
from praxisrecall.services.record_base import (
    RecordHeader,
    RecordServiceBase,
    snapshot,
)

#: Kind of entry in the change history.
ENTITY_RISK_FACTOR = "risk_factor"


@dataclass(frozen=True)
class RiskSummary:
    """
    State and course of one kind of risk factor (US-24).

    attributes:
    - kind: smoking or alcohol
    - status: current state, e.g. "10 Zigaretten pro Tag seit 03.2020"
    - pack_years: pack years of smoking (GR-39), otherwise None
    - periods: course from the earliest to the current entry (GR-38)
    """

    kind: RiskKind
    status: str
    pack_years: Decimal | None
    periods: list[Period]


@dataclass(frozen=True)
class AnamnesisRegister:
    """
    Register "Anamnese" of a record (D04, US-24, US-25).

    attributes:
    - header: record header
    - summaries: state and course of the risk factors, smoking first
    - family: active and lifted entries of the family history
    """

    header: RecordHeader
    summaries: list[RiskSummary]
    family: FamilyHistory


def risk_summaries(patient: Patient, today: date) -> list[RiskSummary]:
    """
    Derive state, course and pack years of every kind (GR-38, GR-39).

    input arguments:
    - patient: stored patient with risk factors
    - today: current day
    dependencies:
    - course, status_text, pack_years
    output arguments:
    One summary per kind, smoking first (list)
    """
    summaries = []
    for kind in RiskKind:
        periods = course(
            (entry.id, entry.amount, entry.since, entry.version)
            for entry in patient.risk_factors
            if entry.kind == kind
        )
        summaries.append(
            RiskSummary(
                kind=kind,
                status=status_text(kind, periods),
                pack_years=pack_years(periods, patient.birth_date, today)
                if kind is RiskKind.SMOKING
                else None,
                periods=periods,
            )
        )
    return summaries


class RiskFactorService(RecordServiceBase):
    """Use cases of the register of risk factors."""

    def register(self, user_id: int, patient_id: int) -> AnamnesisRegister:
        """
        Open the register "Anamnese" (US-24, US-25).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, risk_summaries, family_history
        output arguments:
        Register with the risk factors and the family history; raises
        NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.VIEWED_ANAMNESIS,
            )
            return AnamnesisRegister(
                header=self._header(patient),
                summaries=risk_summaries(patient, self.today()),
                family=family_history(patient),
            )

    def entry(self, patient_id: int, entry_id: int) -> RiskFactor:
        """
        Load one entry for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        dependencies:
        - _entry
        output arguments:
        Detached copy of the stored entry; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            entry = self._entry(uow.session, RiskFactor, patient_id, entry_id)
            uow.session.expunge(entry)
            return entry

    def _apply(
        self,
        patient: Patient,
        entry: RiskFactor,
        kind: RiskKind,
        entered: dict[str, str],
    ) -> None:
        """
        Check the form values and copy them into an entry (GR-38).

        input arguments:
        - patient: stored patient with risk factors
        - entry: new or stored entry
        - kind: kind of the entry
        - entered: form values amount and since
        dependencies:
        - check_risk_factor
        output arguments:
        none; raises ValidationError
        """
        taken = [
            other.since
            for other in patient.risk_factors
            if other.kind == kind and other.id != entry.id
        ]
        data, errors = check_risk_factor(
            kind,
            entered.get("amount", ""),
            entered.get("since", ""),
            self.today(),
            patient.birth_date,
            taken,
        )
        if errors:
            raise ValidationError(errors)
        entry.kind = data.kind
        entry.amount = data.amount
        entry.since = data.since

    def create(
        self,
        user_id: int,
        patient_id: int,
        kind: RiskKind,
        entered: dict[str, str],
    ) -> None:
        """
        Record a new entry of a risk factor (US-24).

        input arguments:
        - user_id: doctor or medical assistant recording the entry
        - patient_id: primary key of the patient
        - kind: smoking or alcohol
        - entered: form values amount and since
        dependencies:
        - _patient, _apply, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            entry = RiskFactor(patient_id=patient_id)
            self._apply(patient, entry, kind, entered)
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_RISK_FACTOR, entry, None)

    def update(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct an entry of a risk factor (GR-07, GR-08).

        input arguments:
        - user_id: doctor or medical assistant correcting the entry
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        - expected_version: version the form was opened with
        - entered: form values amount and since
        dependencies:
        - ensure_version, _apply, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, RiskFactor, patient_id, entry_id)
            ensure_version(entry, expected_version)
            before = snapshot(entry)
            patient = self._patient(uow.session, patient_id)
            self._apply(patient, entry, entry.kind, entered)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_RISK_FACTOR, entry, before
                )
