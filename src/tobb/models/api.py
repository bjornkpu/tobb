"""Pydantic models for TOBB API responses."""

from pydantic import BaseModel, Field


class PersonDetails(BaseModel):
    firstName: str | None = None
    lastName: str | None = None
    email: str | None = None
    phoneNumber: str | None = None

    @property
    def full_name(self) -> str:
        return f"{self.firstName or ''} {self.lastName or ''}".strip()


class IdentificationFields(BaseModel):
    ssbNo: str | None = None
    propertySharedNo: str | None = None


class UnitAddress(BaseModel):
    address: str = ""
    postalCode: str | None = None
    city: str | None = None
    country: str = "NORGE"


class UnitResponse(BaseModel):
    id: str
    identificationFields: IdentificationFields = Field(
        default_factory=IdentificationFields
    )
    unitAddress: UnitAddress = Field(default_factory=UnitAddress)
    tenants: list[str] = Field(default_factory=list)
    tenantsDetails: list[PersonDetails] = Field(default_factory=list)
    owners: list[str] = Field(default_factory=list)
    ownersDetails: list[PersonDetails] = Field(default_factory=list)
    isSubleased: bool = False
    remainingJointDebtAmount: float = 0.0
    clientId: str = ""


class UnitsPageResponse(BaseModel):
    totalCount: int = 0
    totalPageCount: int = 0
    resultCount: int = 0
    morePages: bool = False
    currentPage: int = 0
    result: list[UnitResponse] = Field(default_factory=list)


class TransactionResponse(BaseModel):
    period: int
    balance: float
    text: str
    date: str
    supplierName: str | None = None
    id: int


class TransactionsPageResponse(BaseModel):
    transactions: list[TransactionResponse] = Field(default_factory=list)
    openingBalance: float = 0.0
    closingBalance: float = 0.0
