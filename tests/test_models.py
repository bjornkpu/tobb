"""Tests for domain models."""

from tobb.models.domain import Person, Unit


class TestUnit:
    def test_should_return_last_3_digits_when_ssb_no_is_standard(self) -> None:
        unit = Unit(id="1", ssb_no="H0101", address="Stokkbekken 165")
        assert unit.apartment_number == "101"

    def test_should_return_tenants_when_subleased(self) -> None:
        owner = Person(first_name="Ola", last_name="Nordmann")
        tenant = Person(first_name="Kari", last_name="Nordmann")
        unit = Unit(
            id="1",
            ssb_no="H0101",
            address="Stokkbekken 165",
            is_subleased=True,
            owners=(owner,),
            tenants=(tenant,),
        )
        assert unit.residents == (tenant,)

    def test_should_return_owners_when_not_subleased(self) -> None:
        owner = Person(first_name="Ola", last_name="Nordmann")
        unit = Unit(
            id="1",
            ssb_no="H0101",
            address="Stokkbekken 165",
            owners=(owner,),
        )
        assert unit.residents == (owner,)


class TestPerson:
    def test_should_format_full_name(self) -> None:
        p = Person(first_name="Bjørn", last_name="Punsvik")
        assert p.full_name == "Bjørn Punsvik"
