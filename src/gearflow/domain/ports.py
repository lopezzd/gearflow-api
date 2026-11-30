"""Portas (interfaces abstratas) da camada de dominio para Inversao de Dependencia."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gearflow.domain.entities import Customer, Equipment, Invoice, Rental
from gearflow.domain.enums import (
    CustomerProfile,
    EquipmentCategory,
    EquipmentStatus,
    InvoiceStatus,
    PaymentMethod,
    RentalStatus,
)


class CustomerRepository(ABC):
    """Porta de persistencia para clientes."""

    @abstractmethod
    def save(self, customer: Customer) -> Customer:
        """Persiste ou atualiza um cliente."""

    @abstractmethod
    def get_by_id(self, customer_id: str) -> Customer | None:
        """Busca cliente por identificador."""

    @abstractmethod
    def get_by_email(self, email: str) -> Customer | None:
        """Busca cliente por e-mail normalizado."""

    @abstractmethod
    def get_by_document(self, document: str) -> Customer | None:
        """Busca cliente por documento (CPF/CNPJ)."""

    @abstractmethod
    def list_all(
        self,
        *,
        profile: CustomerProfile | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Customer], int]:
        """Lista clientes com filtros e paginacao."""


class EquipmentRepository(ABC):
    """Porta de persistencia para equipamentos."""

    @abstractmethod
    def save(self, equipment: Equipment) -> Equipment:
        """Persiste ou atualiza um equipamento."""

    @abstractmethod
    def get_by_id(self, equipment_id: str) -> Equipment | None:
        """Busca equipamento por identificador."""

    @abstractmethod
    def get_by_serial(self, serial_number: str) -> Equipment | None:
        """Busca equipamento por numero de serie."""

    @abstractmethod
    def get_many_by_ids(self, equipment_ids: list[str]) -> list[Equipment]:
        """Busca multiplos equipamentos por lista de identificadores."""

    @abstractmethod
    def list_all(
        self,
        *,
        category: EquipmentCategory | None = None,
        status: EquipmentStatus | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Equipment], int]:
        """Lista equipamentos com filtros e paginacao."""


class RentalRepository(ABC):
    """Porta de persistencia para reservas e locacoes."""

    @abstractmethod
    def save(self, rental: Rental) -> Rental:
        """Persiste ou atualiza uma reserva/locacao."""

    @abstractmethod
    def get_by_id(self, rental_id: str) -> Rental | None:
        """Busca reserva por identificador."""

    @abstractmethod
    def delete(self, rental_id: str) -> None:
        """Remove fisicamente uma reserva em rascunho."""

    @abstractmethod
    def list_all(
        self,
        *,
        status: RentalStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Rental], int]:
        """Lista reservas com filtros e paginacao."""

    @abstractmethod
    def find_overlapping_equipment_ids(
        self,
        *,
        equipment_ids: list[str],
        start_date: date,
        end_date: date,
        exclude_rental_id: str | None = None,
    ) -> list[str]:
        """Retorna IDs de equipamentos com reserva CONFIRMED ou ACTIVE sobreposta."""

    @abstractmethod
    def has_open_rentals_for_equipment(self, equipment_id: str) -> bool:
        """Verifica se o equipamento participa de alguma locacao CONFIRMED ou ACTIVE."""


class InvoiceRepository(ABC):
    """Porta de persistencia para faturas."""

    @abstractmethod
    def save(self, invoice: Invoice) -> Invoice:
        """Persiste ou atualiza uma fatura."""

    @abstractmethod
    def get_by_id(self, invoice_id: str) -> Invoice | None:
        """Busca fatura por identificador."""

    @abstractmethod
    def get_by_rental_id(self, rental_id: str) -> Invoice | None:
        """Busca fatura vinculada a uma locacao."""

    @abstractmethod
    def list_all(
        self,
        *,
        status: InvoiceStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Invoice], int]:
        """Lista faturas com filtros e paginacao."""


@dataclass(frozen=True)
class PaymentResult:
    """Resultado padronizado de operacao no gateway externo de pagamentos."""

    transaction_id: str
    approved: bool
    provider_status: str


class PaymentGatewayPort(ABC):
    """Porta de integracao com o provedor externo de pagamentos."""

    @abstractmethod
    def authorize(
        self,
        *,
        rental_id: str,
        customer_id: str,
        amount: Decimal,
        method: PaymentMethod,
    ) -> PaymentResult:
        """Pre-autoriza credito/pagamento na confirmacao da reserva."""

    @abstractmethod
    def charge(
        self,
        *,
        invoice_id: str,
        customer_id: str,
        amount: Decimal,
        method: PaymentMethod,
    ) -> PaymentResult:
        """Efetua cobranca definitiva de uma fatura."""

    @abstractmethod
    def refund(
        self,
        *,
        transaction_id: str,
        amount: Decimal,
    ) -> PaymentResult:
        """Processa estorno total ou parcial de uma transacao aprovada."""

    @abstractmethod
    def get_circuit_state(self) -> dict[str, object]:
        """Retorna o estado atual do circuit breaker para observabilidade."""
