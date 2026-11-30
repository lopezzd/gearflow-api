"""Casos de uso CRUD e ciclo operacional de equipamentos audiovisuais."""

from __future__ import annotations

from decimal import Decimal

from gearflow.domain.entities import Equipment
from gearflow.domain.enums import EquipmentCategory, EquipmentStatus
from gearflow.domain.exceptions import ConflictError, EntityNotFoundError
from gearflow.domain.ports import EquipmentRepository, RentalRepository


class EquipmentService:
    """Orquestra cadastro, atualizacao, manutencao e retirada de catalogo."""

    _BLOCKING_STATUSES = {EquipmentStatus.IN_MAINTENANCE, EquipmentStatus.RETIRED}

    def __init__(
        self,
        equipment_repo: EquipmentRepository,
        rental_repo: RentalRepository,
    ) -> None:
        self._equipment_repo = equipment_repo
        self._rental_repo = rental_repo

    def create_equipment(
        self,
        *,
        name: str,
        category: EquipmentCategory,
        serial_number: str,
        daily_rate: Decimal,
        replacement_value: Decimal,
    ) -> Equipment:
        """Cadastra novo equipamento garantindo numero de serie unico."""
        normalized_serial = serial_number.strip().upper()
        if self._equipment_repo.get_by_serial(normalized_serial) is not None:
            raise ConflictError(
                f"Numero de serie '{normalized_serial}' ja cadastrado.",
                code="DUPLICATE_SERIAL_NUMBER",
            )
        equipment = Equipment.create(
            name=name,
            category=category,
            serial_number=normalized_serial,
            daily_rate=daily_rate,
            replacement_value=replacement_value,
        )
        return self._equipment_repo.save(equipment)

    def get_equipment(self, equipment_id: str) -> Equipment:
        """Recupera equipamento por ID ou lanca EntityNotFoundError."""
        equipment = self._equipment_repo.get_by_id(equipment_id)
        if equipment is None:
            raise EntityNotFoundError("Equipamento", equipment_id)
        return equipment

    def list_equipments(
        self,
        *,
        category: EquipmentCategory | None = None,
        status: EquipmentStatus | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Equipment], int]:
        """Lista equipamentos com filtros por categoria, status e paginacao."""
        return self._equipment_repo.list_all(
            category=category,
            status=status,
            active=active,
            limit=limit,
            offset=offset,
        )

    def update_equipment(
        self,
        equipment_id: str,
        *,
        name: str | None = None,
        category: EquipmentCategory | None = None,
        daily_rate: Decimal | None = None,
        replacement_value: Decimal | None = None,
        status: EquipmentStatus | None = None,
    ) -> Equipment:
        """Atualiza equipamento impedindo manutencao/baixa se houver locacoes abertas."""
        equipment = self.get_equipment(equipment_id)
        if status in self._BLOCKING_STATUSES and self._rental_repo.has_open_rentals_for_equipment(
            equipment_id
        ):
            raise ConflictError(
                "Equipamento possui reservas confirmadas ou ativas em andamento.",
                code="EQUIPMENT_HAS_OPEN_RENTALS",
                details={"equipment_id": equipment_id, "target_status": status.value},
            )
        equipment.update(
            name=name,
            category=category,
            daily_rate=daily_rate,
            replacement_value=replacement_value,
            status=status,
        )
        return self._equipment_repo.save(equipment)

    def retire_equipment(self, equipment_id: str) -> Equipment:
        """Remove equipamento de operacao (soft delete) se nao houver reservas abertas."""
        equipment = self.get_equipment(equipment_id)
        if self._rental_repo.has_open_rentals_for_equipment(equipment_id):
            raise ConflictError(
                "Nao e possivel aposentar equipamento com reservas confirmadas ou ativas.",
                code="EQUIPMENT_HAS_OPEN_RENTALS",
                details={"equipment_id": equipment_id},
            )
        equipment.retire()
        return self._equipment_repo.save(equipment)
