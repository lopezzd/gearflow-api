"""Endpoints CRUD para catalogo e estado operacional de equipamentos (/api/v1/equipments)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from gearflow.api.dependencies import EquipmentServiceDep
from gearflow.api.schemas import (
    EquipmentCreateRequest,
    EquipmentResponse,
    EquipmentUpdateRequest,
    PaginatedEquipmentsResponse,
)
from gearflow.domain.enums import EquipmentCategory, EquipmentStatus

router = APIRouter(prefix="/api/v1/equipments", tags=["Equipments"])


@router.post("", response_model=EquipmentResponse, status_code=status.HTTP_201_CREATED)
def create_equipment(
    payload: EquipmentCreateRequest,
    service: EquipmentServiceDep,
) -> EquipmentResponse:
    """Cadastra um equipamento audiovisual serializado no catalogo."""
    equipment = service.create_equipment(
        name=payload.name,
        category=payload.category,
        serial_number=payload.serial_number,
        daily_rate=payload.daily_rate,
        replacement_value=payload.replacement_value,
    )
    return EquipmentResponse.from_entity(equipment)


@router.get("", response_model=PaginatedEquipmentsResponse)
def list_equipments(
    service: EquipmentServiceDep,
    category: EquipmentCategory | None = None,
    equipment_status: Annotated[EquipmentStatus | None, Query(alias="status")] = None,
    active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedEquipmentsResponse:
    """Lista equipamentos filtrados por categoria, status operacional e paginacao."""
    equipments, total = service.list_equipments(
        category=category,
        status=equipment_status,
        active=active,
        limit=limit,
        offset=offset,
    )
    return PaginatedEquipmentsResponse(
        items=[EquipmentResponse.from_entity(eq) for eq in equipments],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{equipment_id}", response_model=EquipmentResponse)
def get_equipment(equipment_id: str, service: EquipmentServiceDep) -> EquipmentResponse:
    """Consulta detalhes de um equipamento por ID."""
    return EquipmentResponse.from_entity(service.get_equipment(equipment_id))


@router.put("/{equipment_id}", response_model=EquipmentResponse)
def update_equipment(
    equipment_id: str,
    payload: EquipmentUpdateRequest,
    service: EquipmentServiceDep,
) -> EquipmentResponse:
    """Atualiza tarifa diaria, atributos ou status operacional (ex: IN_MAINTENANCE)."""
    equipment = service.update_equipment(
        equipment_id,
        name=payload.name,
        category=payload.category,
        daily_rate=payload.daily_rate,
        replacement_value=payload.replacement_value,
        status=payload.status,
    )
    return EquipmentResponse.from_entity(equipment)


@router.delete("/{equipment_id}", response_model=EquipmentResponse)
def retire_equipment(equipment_id: str, service: EquipmentServiceDep) -> EquipmentResponse:
    """Aposenta equipamento (RETIRED) caso nao possua reservas abertas."""
    return EquipmentResponse.from_entity(service.retire_equipment(equipment_id))
