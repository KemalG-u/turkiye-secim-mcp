"""FastMCP sunucusu ve komut satırı: ince katman. Tüm iş mantığı service.py ve analysis.py içindedir.

Araç açıklamaları İngilizce (LLM-dostu), parametre değerleri Türkçe ASCII (karar.md §4).
Dönen her sözlük ``sources``, ``snapshot_date``, ``caveats`` ve ``data_label`` ("ham") taşır.

Komut satırı::

    turkiye-secim-mcp                       # MCP sunucusu (stdio)
    turkiye-secim-mcp --hazirla             # tüm seçimlerin il+ilçe verisini bir kerede indir
    turkiye-secim-mcp --hazirla 2023-05-14-mv 2018-06-24-mv
    turkiye-secim-mcp --durum               # hangi seçim hazır
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from . import __version__
from .analysis import Analysis
from .catalog import ELECTIONS, get_election
from .service import SECONDS_PER_REQUEST, DataNotReadyError, PlaceError, SecimService, UnsupportedError
from .ysk import YskError

INSTRUCTIONS = (
    "Turkish election results from the YSK Open Data API: parliamentary elections 2011, Jun 2015, Nov 2015, "
    "2018, 2023; presidential elections 2014, 2018, 2023 (rounds 1 and 2); local elections 31 Mar 2019 and "
    "31 Mar 2024 (metropolitan mayor and mayor races; plus the 23 Jun 2019 Istanbul re-run); constitutional "
    "referendums 2010 and 2017 (EVET/HAYIR); at Turkey, province (il) and district (ilce) level, plus "
    "cross-election comparison and district rankings. In LOCAL elections 'ilce' means the municipality: every "
    "district-centre municipality and every belde municipality is its own row (belde rows are named "
    "'DISTRICT - BELDE'); in the mayor election (belediye_baskani) 'il' and 'turkiye' are sums of many separate "
    "races, in the metropolitan one (buyuksehir_belediye_baskani) 'turkiye' is the sum of the 30 metropolitan "
    "provinces. Always read each election's 'note' (list_elections) before interpreting local results. All figures "
    "are RAW API totals, not officially declared results: alliance-marked votes (2018, 2023) are not distributed "
    "to parties, so party totals can be lower than the YSK-declared ones; get_sources lists, per election, the "
    "official reference and how the API differs from it. Always quote the 'data_label' and 'sources' fields. "
    "The package ships no election data: it is downloaded into the user's cache on first use. Province-level "
    "questions are fast right away; Turkey-wide district questions need a one-time download per election (about "
    "1.5 minutes): if a tool says the district data is not ready, tell the user plainly and call prepare_data "
    "(repeat until complete=true) or ask them to run `turkiye-secim-mcp --hazirla`. Do not infer or comment "
    "politically beyond the returned numbers."
)


def create_server(service: SecimService | None = None) -> FastMCP:
    svc = service or SecimService()
    analysis = Analysis(svc)
    mcp = FastMCP("turkiye-secim-mcp", instructions=INSTRUCTIONS, version=__version__)

    def guarded(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except KeyError as e:
            raise ToolError(str(e.args[0])) from e
        except (PlaceError, UnsupportedError, DataNotReadyError) as e:
            raise ToolError(str(e)) from e
        except YskError as e:
            raise ToolError(f"YSK verisi alınamadı: {e}") from e

    @mcp.tool
    def list_elections(kind: Literal["milletvekili", "cumhurbaskani", "halkoylamasi",
                                     "buyuksehir_belediye_baskani", "belediye_baskani"] | None = None,
                       year_from: int | None = None, year_to: int | None = None) -> dict:
        """List the elections available in this server with ids, dates, kind and supported levels (turkiye,
        il, ilce): parliamentary 2011, 2015 June, 2015 November, 2018, 2023; presidential 2014, 2018, 2023
        (rounds 1 and 2); referendums 2010 and 2017 (kind 'halkoylamasi', EVET/HAYIR); local 2019 and 2024:
        'buyuksehir_belediye_baskani' (metropolitan mayor, 30 provinces; also the 23 June 2019 Istanbul
        re-run) and 'belediye_baskani' (all other mayor races). Local elections carry a 'note' explaining what
        'il' and 'ilce' (= municipality) mean for them; read it."""
        return {"elections": svc.list_elections(kind, year_from, year_to),
                "data_label": "ham",
                "caveats": ["Kapsam: 2011-2023 milletvekili, 2014-2023 cumhurbaşkanı, 2010 ve 2017 halkoylaması, "
                            "2019 ve 2024 yerel (büyükşehir ve belediye başkanlığı) seçimleri. Belediye meclisi, il "
                            "genel meclisi, muhtarlık, sandık düzeyi ve 2009/2014 yerel seçimleri bu sürümde yok."]}

    @mcp.tool
    def search_place(query: str, level: Literal["il", "ilce"] | None = None, limit: int = 5,
                     election: str | None = None) -> dict:
        """Find a province (il) or district (ilce) by name. Case, Turkish characters and accents are
        ignored ('hatay', 'ISKENDERUN', 'urfa' all work). Province search always works; district search
        needs the one-time district download (see prepare_data) and says so if it is missing. Pass 'election'
        (e.g. a local election id) to search that election's own units: in local elections these are
        municipalities, including belde municipalities named 'DISTRICT - BELDE'."""
        return guarded(svc.search_place, query, level, limit, election)

    @mcp.tool
    def get_results(election: str, province: str | None = None, district: str | None = None,
                    office: Literal["milletvekili", "cumhurbaskani", "halkoylamasi",
                                    "buyuksehir_belediye_baskani", "belediye_baskani"] | None = None,
                    vote_basis: Literal["raw", "alliance_distributed"] = "raw") -> dict:
        """Vote totals for an election at Turkey, province or district level (omit province for Turkey;
        pass province, plus district for a district). 'election' is an id from list_elections, e.g.
        '2023-05-14-mv'. Returns RAW YSK API figures (data_label='ham'): registered voters, turnout, valid
        and invalid votes, and per-party (or per-candidate; referendums: 'choices' EVET/HAYIR) votes with
        percent of valid votes. Alliance votes are listed separately and never distributed;
        vote_basis='alliance_distributed' is not available. In local elections 'district' selects a
        municipality (district-centre or belde, e.g. 'Besni' or 'Besni - Kesmetepe'); a province result is the
        sum of all mayor races there (belediye_baskani) or the metropolitan mayor race
        (buyuksehir_belediye_baskani)."""
        return guarded(svc.get_results, election, province, district, office, vote_basis)

    @mcp.tool
    def get_turnout(election: str, level: Literal["il", "ilce"] = "il", province: str | None = None,
                    order: Literal["asc", "desc"] = "asc", top_n: int = 10) -> dict:
        """Voter turnout (registered voters, voters who voted, turnout percent) ranked by turnout.
        level='il' ranks provinces (or returns one province if 'province' is given); level='ilce'
        returns the districts of the given province, or all districts of Turkey when province is omitted
        (that needs the one-time district download, see prepare_data). RAW YSK API figures.
        scope_total holds the total for the whole scope."""
        return guarded(svc.get_turnout, election, level, province, order, top_n)

    @mcp.tool
    def compare_elections(election_a: str, election_b: str, province: str | None = None,
                          district: str | None = None, party: str | None = None,
                          level: Literal["il", "ilce"] | None = None, top_n: int = 10,
                          order: Literal["asc", "desc"] = "desc") -> dict:
        """Compare two elections (A = earlier, B = later): change in vote share (percentage POINTS, B minus A),
        votes and turnout. With no province/district/level it compares Turkey as a whole (all parties).
        With province it compares that province; with province+district one district. With level='il' (or
        level='ilce', optionally with province) it returns a table of units sorted by the change in
        'party' (or by turnout change if no party is given), biggest rise first (order='desc'). Party and
        candidate names are matched by name across elections; a documented lineage note is attached when a
        party did not run under its own name (e.g. HDP 2018 vs Yesil Sol Parti 2023); votes are never merged.
        Turkey-wide district tables need the one-time district download for both elections (prepare_data).
        RAW YSK API figures."""
        return guarded(analysis.compare_elections, election_a, election_b, province, district, party, level,
                       top_n, order)

    @mcp.tool
    def rank_districts(election: str, party: str | None = None,
                       metric: Literal["pct", "votes", "turnout", "change_vs"] = "pct",
                       province: str | None = None, compare_to: str | None = None,
                       order: Literal["asc", "desc"] = "desc", top_n: int = 10) -> dict:
        """Rank districts (ilce) by a party's vote share ('pct'), votes ('votes'), turnout ('turnout', no party
        needed) or the change in vote share versus another election ('change_vs', needs compare_to; change =
        election minus compare_to, percentage points). Within one province (province given) or across Turkey
        (province omitted; needs the one-time district download for the election, see prepare_data).
        Districts are matched across elections by (province, district name); unmatched ones are counted in
        'unmatched'. RAW YSK API figures."""
        return guarded(analysis.rank_districts, election, party, metric, province, compare_to, order, top_n)

    @mcp.tool
    def get_sources() -> dict:
        """Provenance of every dataset: data owner (YSK), API base, per election the endpoints used, download
        dates, official reference (YSK decision / Official Gazette), what 'ham' (raw) means versus official
        results, the licence note, the party lineage table with its sources, and fetch politeness settings."""
        return guarded(analysis.get_sources)

    @mcp.tool
    def prepare_data(election: str | None = None, max_seconds: int = 45) -> dict:
        """Download the district-level data of an election to this computer (one-time, ~81 small requests,
        about 1.5 minutes; YSK is queried politely, at most 2 requests per second). Call with election=None
        to see the status of all elections. Each call downloads for at most max_seconds (default 45) and can
        be repeated; progress is kept. 'complete': true means district queries for that election are fast."""
        def run() -> dict:
            if election is None:
                return {"status": svc.data_status(),
                        "message": ("ready=true olan seçimlerde ilçe sorguları hızlıdır. Hazır olmayan için "
                                    "prepare_data(election=...) çağırın (ya da terminalde "
                                    "`turkiye-secim-mcp --hazirla`).")}
            e = get_election(election)
            return svc.prepare(e, max_seconds=max(5, min(int(max_seconds), 110)))
        return guarded(run)

    return mcp


# --------------------------------------------------------------------------- komut satırı
def _cli_hazirla(ids: list[str]) -> int:
    svc = SecimService()
    if ids and ids != ["hepsi"]:
        try:
            elections = [get_election(i) for i in ids]
        except KeyError as e:
            print(e.args[0], file=sys.stderr)
            return 2
    else:
        elections = list(ELECTIONS)
    est = int(len(elections) * 95 * SECONDS_PER_REQUEST)
    print(f"Hazırlık: {len(elections)} seçim, seçim başına en çok ~95 küçük istek (YSK'ya nazik: en çok 2 istek/sn). "
          f"Tahmini toplam ~{max(1, round(est / 60))} dk. Kesilirse yeniden çalıştırın, kalan yerden devam eder. "
          f"Önbellek: {svc.client.cache_dir}", file=sys.stderr)
    t0 = time.monotonic()
    req0 = svc.client.network_requests
    for e in elections:
        last = {"t": 0.0}

        def progress(done: int, total: int, label: str) -> None:
            now = time.monotonic()
            if done in (0, total) or now - last["t"] >= 5:
                print(f"  [{done}/{total}] {label}", file=sys.stderr, flush=True)
                last["t"] = now

        try:
            r = svc.prepare(e, progress=progress)
        except YskError as err:
            print(f"HATA ({e.id}): {err}", file=sys.stderr)
            return 1
        print(f"{e.id}: {r['ilce_done']}/{r['ilce_total']} il, {r['requests_made']} istek, "
              f"{r['elapsed_seconds']} sn", file=sys.stderr, flush=True)
    total_req = svc.client.network_requests - req0
    print(f"Bitti: toplam {total_req} YSK isteği, {round(time.monotonic() - t0, 1)} sn. "
          f"Artık il/ilçe sorguları ağsız ve hızlıdır.", file=sys.stderr)
    return 0


def _cli_durum() -> int:
    svc = SecimService()
    print(f"Önbellek: {svc.client.cache_dir}")
    for row in svc.data_status():
        mark = "hazır" if row["ready"] else f"{row['ilce_done']}/{row['ilce_total']} il"
        print(f"  {row['id']:<16} ilçe verisi: {mark}")
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="turkiye-secim-mcp", description=(
        "Türkiye seçim sonuçları MCP sunucusu (YSK Açık Veri API'si). Argümansız çalışınca MCP sunucusu (stdio) başlar."))
    parser.add_argument("--hazirla", nargs="*", metavar="SECIM_ID", default=None,
                        help="seçimlerin il+ilçe verisini bir kerede indir (kimlik vermezseniz hepsi)")
    parser.add_argument("--durum", action="store_true", help="hangi seçim verisinin hazır olduğunu göster")
    parser.add_argument("--version", action="version", version=f"turkiye-secim-mcp {__version__}")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows konsolunda Türkçe karakter hatası olmasın
        if (args.hazirla is not None or args.durum) and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if args.hazirla is not None:
        raise SystemExit(_cli_hazirla(args.hazirla))
    if args.durum:
        raise SystemExit(_cli_durum())
    create_server().run(show_banner=False)  # stdio


if __name__ == "__main__":
    main()
