"""Enumeracoes do dominio de locacao audiovisual GearFlow."""

from enum import StrEnum


class CustomerProfile(StrEnum):
    """Perfis comerciais de clientes suportados pelo sistema."""

    INDIVIDUAL = "INDIVIDUAL"
    CORPORATE = "CORPORATE"
    PARTNER_STUDIO = "PARTNER_STUDIO"


class EquipmentCategory(StrEnum):
    """Categorias de equipamentos audiovisuais disponiveis no catalogo."""

    CAMERA = "CAMERA"
    LENS = "LENS"
    LIGHTING = "LIGHTING"
    AUDIO = "AUDIO"
    RIGGING = "RIGGING"
    DRONE = "DRONE"


class EquipmentStatus(StrEnum):
    """Estados operacionais de uma unidade fisica de equipamento."""

    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    IN_MAINTENANCE = "IN_MAINTENANCE"
    RETIRED = "RETIRED"


class RentalStatus(StrEnum):
    """Estados do ciclo de vida de uma reserva/locacao."""

    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    ACTIVE = "ACTIVE"
    RETURNED = "RETURNED"
    CANCELLED = "CANCELLED"


class AddonType(StrEnum):
    """Servicos adicionais opcionais aplicaveis a uma locacao."""

    DAMAGE_INSURANCE = "DAMAGE_INSURANCE"
    EXPRESS_DELIVERY = "EXPRESS_DELIVERY"
    OPERATOR_TECHNICIAN = "OPERATOR_TECHNICIAN"


class InvoiceStatus(StrEnum):
    """Estados financeiros de uma fatura de locacao."""

    PENDING = "PENDING"
    PAID = "PAID"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"
    REFUNDED = "REFUNDED"
    CANCELLED = "CANCELLED"


class PaymentMethod(StrEnum):
    """Meios de pagamento aceitos na liquidacao de faturas."""

    CREDIT_CARD = "CREDIT_CARD"
    PIX = "PIX"
    CORPORATE_INVOICE = "CORPORATE_INVOICE"
