"""Casos de uso CRUD e regras comerciais de clientes."""

from __future__ import annotations

from decimal import Decimal

from gearflow.domain.entities import Customer
from gearflow.domain.enums import CustomerProfile
from gearflow.domain.exceptions import ConflictError, EntityNotFoundError
from gearflow.domain.factories import CustomerPolicyFactory
from gearflow.domain.ports import CustomerRepository


class CustomerService:
    """Orquestra operacoes CRUD e politicas de clientes."""

    def __init__(self, customer_repo: CustomerRepository) -> None:
        self._customer_repo = customer_repo

    def create_customer(
        self,
        *,
        name: str,
        email: str,
        document: str,
        profile: CustomerProfile,
        credit_limit: Decimal | None = None,
    ) -> Customer:
        """Cadastra um novo cliente aplicando limite padrao do perfil quando omitido."""
        normalized_email = email.strip().lower()
        normalized_doc = document.strip()
        if self._customer_repo.get_by_email(normalized_email) is not None:
            raise ConflictError(
                f"Ja existe cliente cadastrado com o e-mail '{normalized_email}'.",
                code="DUPLICATE_EMAIL",
            )
        if self._customer_repo.get_by_document(normalized_doc) is not None:
            raise ConflictError(
                f"Ja existe cliente cadastrado com o documento '{normalized_doc}'.",
                code="DUPLICATE_DOCUMENT",
            )
        resolved_limit = (
            credit_limit
            if credit_limit is not None
            else CustomerPolicyFactory.get_default_policy(profile).credit_limit
        )
        customer = Customer.create(
            name=name,
            email=normalized_email,
            document=normalized_doc,
            profile=profile,
            credit_limit=resolved_limit,
        )
        return self._customer_repo.save(customer)

    def get_customer(self, customer_id: str) -> Customer:
        """Recupera cliente por ID ou lanca EntityNotFoundError."""
        customer = self._customer_repo.get_by_id(customer_id)
        if customer is None:
            raise EntityNotFoundError("Cliente", customer_id)
        return customer

    def list_customers(
        self,
        *,
        profile: CustomerProfile | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Customer], int]:
        """Lista clientes com filtros e paginacao."""
        return self._customer_repo.list_all(
            profile=profile,
            active=active,
            limit=limit,
            offset=offset,
        )

    def update_customer(
        self,
        customer_id: str,
        *,
        name: str | None = None,
        email: str | None = None,
        profile: CustomerProfile | None = None,
        credit_limit: Decimal | None = None,
    ) -> Customer:
        """Atualiza dados cadastrais do cliente validando unicidade de e-mail."""
        customer = self.get_customer(customer_id)
        if email is not None:
            normalized = email.strip().lower()
            existing = self._customer_repo.get_by_email(normalized)
            if existing is not None and existing.id != customer.id:
                raise ConflictError(
                    f"Ja existe cliente cadastrado com o e-mail '{normalized}'.",
                    code="DUPLICATE_EMAIL",
                )
        customer.update(
            name=name,
            email=email,
            profile=profile,
            credit_limit=credit_limit,
        )
        return self._customer_repo.save(customer)

    def deactivate_customer(self, customer_id: str) -> Customer:
        """Realiza desativacao logica (soft delete) do cliente."""
        customer = self.get_customer(customer_id)
        customer.deactivate()
        return self._customer_repo.save(customer)
