"""FastMCP sunucusu: ince katman. Tüm iş mantığı service.py içindedir.

Araç açıklamaları İngilizce (LLM-dostu), parametre değerleri Türkçe ASCII (karar.md §4).
Dönen her sözlük ``sources``, ``snapshot_date``, ``caveats`` ve ``data_label`` ("ham") taşır.
"""

from __future__ import annotations

from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from . import __version__
from .catalog import ELECTIONS
from .service import PlaceError, SecimService, UnsupportedError
from .ysk import YskError

INSTRUCTIONS = (
    "Turkish election results (2023 parliamentary and presidential, rounds 1 and 2) from the YSK Open Data "
    "API. All figures are RAW API totals, not officially declared results: alliance-marked votes are not "
    "distributed to parties, so party totals can be lower than the YSK-declared ones. Always quote the "
    "'data_label' and 'sources' fields. Data is downloaded to the user's cache on first use; the package "
    "ships no election data. Do not infer or comment politically beyond the returned numbers."
)


def create_server(service: SecimService | None = None) -> FastMCP:
    svc = service or SecimService()
    mcp = FastMCP("turkiye-secim-mcp", instructions=INSTRUCTIONS, version=__version__)

    def guarded(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except KeyError as e:
            raise ToolError(str(e.args[0])) from e
        except (PlaceError, UnsupportedError) as e:
            raise ToolError(str(e)) from e
        except YskError as e:
            raise ToolError(f"YSK verisi alınamadı: {e}") from e

    @mcp.tool
    def list_elections(kind: Literal["milletvekili", "cumhurbaskani"] | None = None,
                       year_from: int | None = None, year_to: int | None = None) -> dict:
        """List the elections available in this server (v0.1: 2023 parliamentary, 2023 presidential
        round 1 and round 2) with their ids, dates and supported levels (turkiye, il, ilce)."""
        return {"elections": svc.list_elections(kind, year_from, year_to),
                "data_label": "ham",
                "caveats": ["Dilim 1 kapsamı: yalnız 2023 genel seçimleri; diğer seçimler sonraki sürümlerde."]}

    @mcp.tool
    def search_place(query: str, level: Literal["il", "ilce"] | None = None, limit: int = 5) -> dict:
        """Find a province (il) or district (ilce) by name. Case, Turkish characters and accents are
        ignored ('hatay', 'ISKENDERUN', 'urfa' all work). The first district search downloads the district
        index once (about 90 small requests) and may return a partial list with a note; repeat the call."""
        return guarded(svc.search_place, query, level, limit)

    @mcp.tool
    def get_results(election: str, province: str | None = None, district: str | None = None,
                    office: Literal["milletvekili", "cumhurbaskani"] | None = None,
                    vote_basis: Literal["raw", "alliance_distributed"] = "raw") -> dict:
        """Vote totals for an election at Turkey, province or district level (omit province for Turkey;
        pass province, plus district for a district). 'election' is an id from list_elections, e.g.
        '2023-05-14-mv'. Returns RAW YSK API figures (data_label='ham'): registered voters, turnout, valid
        and invalid votes, and per-party (or per-candidate) votes with percent of valid votes. Alliance
        votes are listed separately and never distributed; vote_basis='alliance_distributed' is not
        available in v0.1."""
        return guarded(svc.get_results, election, province, district, office, vote_basis)

    @mcp.tool
    def get_turnout(election: str, level: Literal["il", "ilce"] = "il", province: str | None = None,
                    order: Literal["asc", "desc"] = "asc", top_n: int = 10) -> dict:
        """Voter turnout (registered voters, voters who voted, turnout percent) ranked by turnout.
        level='il' ranks provinces (or returns one province if 'province' is given); level='ilce'
        returns the districts of the given province (province is required in v0.1). RAW YSK API figures.
        scope_total holds the total for the whole scope."""
        return guarded(svc.get_turnout, election, level, province, order, top_n)

    return mcp


def main() -> None:
    create_server().run(show_banner=False)  # stdio


if __name__ == "__main__":
    main()
