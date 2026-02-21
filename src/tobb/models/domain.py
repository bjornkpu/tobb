"""Domain models — frozen dataclasses for business entities."""

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Person:
    first_name: str
    last_name: str
    email: str | None = None
    phone: str | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass(frozen=True)
class Unit:
    id: str
    ssb_no: str = ""
    address: str = ""
    is_subleased: bool = False
    remaining_joint_debt: float = 0.0
    owners: tuple[Person, ...] = field(default_factory=tuple)
    tenants: tuple[Person, ...] = field(default_factory=tuple)

    @property
    def apartment_number(self) -> str:
        return self.ssb_no[-3:] if len(self.ssb_no) >= 3 else self.ssb_no

    @property
    def residents(self) -> tuple[Person, ...]:
        return self.tenants if self.is_subleased and self.tenants else self.owners


@dataclass(frozen=True)
class Transaction:
    id: int
    date: str
    text: str
    amount: float
    balance: float
    period: int
    supplier_name: str | None = None


@dataclass(frozen=True)
class MonthlyBalance:
    year: int
    month: int
    opening_balance: float
    closing_balance: float
    transactions: tuple[Transaction, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Vendor:
    name: str
    total_amount: float = 0.0
    invoice_count: int = 0
    category: str | None = None
    org_number: str | None = None
    org_form: str | None = None
    industry: str | None = None
    is_bankrupt: bool = False


@dataclass(frozen=True)
class Invoice:
    vendor: str
    amount: float
    invoice_date: date
    due_date: date | None = None
