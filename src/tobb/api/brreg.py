"""Brønnøysundregistrene (Brreg) API client — vendor enrichment."""

from dataclasses import dataclass

import httpx

BASE_URL = "https://data.brreg.no/enhetsregisteret/api"


@dataclass(frozen=True)
class Enhet:
    navn: str
    organisasjonsnummer: str
    organisasjonsform: str | None = None
    poststed: str | None = None
    postnummer: str | None = None
    naeringskode1: str | None = None
    hjemmeside: str | None = None
    konkurs: bool = False

    @classmethod
    def from_api(cls, data: dict) -> Enhet:
        return cls(
            navn=data.get("navn", ""),
            organisasjonsnummer=data.get("organisasjonsnummer", ""),
            organisasjonsform=(
                data.get("organisasjonsform", {}).get("kode")
                if data.get("organisasjonsform")
                else None
            ),
            poststed=(
                data.get("postadresse", {}).get("poststed")
                if data.get("postadresse")
                else None
            ),
            postnummer=(
                data.get("postadresse", {}).get("postnummer")
                if data.get("postadresse")
                else None
            ),
            naeringskode1=(
                data.get("naeringskode1", {}).get("beskrivelse")
                if data.get("naeringskode1")
                else None
            ),
            hjemmeside=data.get("hjemmeside"),
            konkurs=data.get("konkurs", False),
        )


async def search_by_name(name: str, *, size: int = 5) -> list[Enhet]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BASE_URL}/enheter", params={"navn": name, "size": size}
        )
        resp.raise_for_status()
        data = resp.json()
        enheter = data.get("_embedded", {}).get("enheter", [])
        return [Enhet.from_api(e) for e in enheter]


async def lookup(name: str) -> Enhet | None:
    results = await search_by_name(name, size=1)
    return results[0] if results else None
