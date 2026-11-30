"""Servico de aplicacao responsavel por disponibilidade e prevencao de overbooking."""

from __future__ import annotations

from datetime import date

from gearflow.domain.entities import Equipment
from gearflow.domain.enums import EquipmentStatus
from gearflow.domain.exceptions import BusinessRuleError, ConflictError, EntityNotFoundError
from gearflow.domain.ports import EquipmentRepository, RentalRepository


class AvailabilityService:
    """Valida estado operacional e agenda dos equipamentos sem sobreposicao de datas."""

    _UNAVAILABLE_STATUSES = {EquipmentStatus.IN_MAINTENANCE, EquipmentStatus.RETIRED}

    def __init__(
        self,
        equipment_repo: EquipmentRepository,
        rental_repo: RentalRepository,
    ) -> None:
        self._equipment_repo = equipment_repo
        self._rental_repo = rental_repo

    def ensure_equipments_available(
        self,
        *,
        equipment_ids: list[str],
        start_date: date,
        end_date: date,
        exclude_rental_id: str | None = None,
    ) -> list[Equipment]:
        """Verifica existencia, estado operacional e conflito de datas dos equipamentos."""
        equipments = self._equipment_repo.get_many_by_ids(equipment_ids)
        by_id = {eq.id: eq for eq in equipments}
        self._ensure_all_exist_and_operational(equipment_ids, by_id)

        conflicting_ids = self._rental_repo.find_overlapping_equipment_ids(
            equipment_ids=equipment_ids,
            start_date=start_date,
            end_date=end_date,
            exclude_rental_id=exclude_rental_id,
        )
        if conflicting_ids:
            raise ConflictError(
                "Um ou mais equipamentos ja estao reservados no periodo solicitado.",
                code="EQUIPMENT_OVERBOOKING",
                details={
                    "conflicting_equipment_ids": conflicting_ids,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                },
            )
        return [by_id[eq_id] for eq_id in equipment_ids]

    def _ensure_all_exist_and_operational(
        self,
        equipment_ids: list[str],
        by_id: dict[str, Equipment],
    ) -> None:
        """Valida se todos os IDs existem e estao aptos para locacao."""
        for eq_id in equipment_ids:
            equipment = by_id.get(eq_id)
            if equipment is None:
                raise EntityNotFoundError("Equipamento", eq_id)
            if not equipment.active or equipment.status in self._UNAVAILABLE_STATUSES:
                raise BusinessRuleError(
                    f"Equipamento '{equipment.name}' indisponivel ({equipment.status.value}).",
                    code="EQUIPMENT_UNAVAILABLE",
                    details={"equipment_id": eq_id, "status": equipment.status.value},
                )
