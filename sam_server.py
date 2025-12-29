import os
from datetime import datetime, timedelta
import httpx
from fastmcp import FastMCP

mcp = FastMCP("samgov-mcp")

SAM_API_KEY = os.environ.get("SAM_GOV_API_KEY")
if not SAM_API_KEY:
    raise RuntimeError("Missing SAM_GOV_API_KEY env var")

SAM_BASE = "https://api.sam.gov"


async def sam_get(path: str, params: dict):
    """Make authenticated GET request to SAM.gov API."""
    params = {k: v for k, v in params.items() if v is not None}
    params["api_key"] = SAM_API_KEY
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(f"{SAM_BASE}{path}", params=params, headers={"Accept": "application/json"})
        r.raise_for_status()
        return r.json()


def format_date(days_ago: int = 0) -> str:
    """Format date as MM/dd/yyyy for SAM.gov API."""
    dt = datetime.now() - timedelta(days=days_ago)
    return dt.strftime("%m/%d/%Y")


@mcp.tool
async def search_opportunities(
    title: str | None = None,
    posted_from: str | None = None,
    posted_to: str | None = None,
    naics_code: str | None = None,
    classification_code: str | None = None,
    state: str | None = None,
    set_aside: str | None = None,
    solicitation_number: str | None = None,
    procurement_type: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> dict:
    """
    Search federal contract opportunities on SAM.gov.

    Args:
        title: Search by opportunity title (partial match)
        posted_from: Start date in MM/dd/yyyy format (defaults to 30 days ago)
        posted_to: End date in MM/dd/yyyy format (defaults to today)
        naics_code: NAICS code filter (max 6 digits, e.g., "541512" for Computer Systems Design)
        classification_code: Product/service classification code
        state: Place of performance state (e.g., "CA", "NY")
        set_aside: Set-aside type code (SBA, 8A, HUBZone, SDVOSB, WOSB, etc.)
        solicitation_number: Specific solicitation number
        procurement_type: Type code - u(Justification), p(Presolicitation), a(Award), r(Sources Sought), s(Special Notice), o(Solicitation), g(Sale of Surplus), k(Combined Synopsis/Solicitation), i(Intent to Bundle)
        limit: Results per page (max 1000, default 25)
        offset: Page offset (default 0)

    Returns:
        Dict with total_records count and list of opportunities
    """
    if not posted_from:
        posted_from = format_date(30)
    if not posted_to:
        posted_to = format_date(0)

    data = await sam_get(
        "/opportunities/v2/search",
        {
            "title": title,
            "postedFrom": posted_from,
            "postedTo": posted_to,
            "ncode": naics_code,
            "ccode": classification_code,
            "state": state,
            "typeOfSetAside": set_aside,
            "solnum": solicitation_number,
            "ptype": procurement_type,
            "limit": limit,
            "offset": offset,
        },
    )

    opportunities = []
    for opp in data.get("opportunitiesData", []):
        award = opp.get("award") or {}
        pop = opp.get("placeOfPerformance") or {}
        pop_city = pop.get("city", {})
        pop_state = pop.get("state", {})

        opportunities.append({
            "notice_id": opp.get("noticeId"),
            "title": opp.get("title"),
            "solicitation_number": opp.get("solicitationNumber"),
            "type": opp.get("type"),
            "posted_date": opp.get("postedDate"),
            "response_deadline": opp.get("responseDeadLine"),
            "naics_code": opp.get("naicsCode"),
            "classification_code": opp.get("classificationCode"),
            "set_aside": opp.get("typeOfSetAsideDescription"),
            "place_of_performance": {
                "city": pop_city.get("name") if isinstance(pop_city, dict) else pop_city,
                "state": pop_state.get("name") if isinstance(pop_state, dict) else pop_state,
                "zip": pop.get("zip"),
            },
            "award_amount": award.get("amount"),
            "award_date": award.get("date"),
            "awardee": award.get("awardee", {}).get("name") if award.get("awardee") else None,
            "ui_link": opp.get("uiLink"),
        })

    return {
        "total_records": data.get("totalRecords", 0),
        "count": len(opportunities),
        "offset": offset,
        "opportunities": opportunities,
    }


@mcp.tool
async def get_opportunity_by_id(notice_id: str) -> dict:
    """
    Get a specific opportunity by its notice ID.

    Args:
        notice_id: The SAM.gov notice ID

    Returns:
        Opportunity details or empty result if not found
    """
    data = await sam_get(
        "/opportunities/v2/search",
        {
            "noticeid": notice_id,
            "postedFrom": format_date(365),
            "postedTo": format_date(0),
            "limit": 1,
        },
    )

    opportunities = data.get("opportunitiesData", [])
    if not opportunities:
        return {"found": False, "message": f"No opportunity found with notice ID: {notice_id}"}

    opp = opportunities[0]
    award = opp.get("award") or {}
    pop = opp.get("placeOfPerformance") or {}
    office = opp.get("officeAddress") or {}
    contacts = opp.get("pointOfContact", [])

    return {
        "found": True,
        "notice_id": opp.get("noticeId"),
        "title": opp.get("title"),
        "solicitation_number": opp.get("solicitationNumber"),
        "type": opp.get("type"),
        "base_type": opp.get("baseType"),
        "posted_date": opp.get("postedDate"),
        "response_deadline": opp.get("responseDeadLine"),
        "archive_date": opp.get("archiveDate"),
        "naics_code": opp.get("naicsCode"),
        "classification_code": opp.get("classificationCode"),
        "set_aside": opp.get("typeOfSetAsideDescription"),
        "place_of_performance": {
            "city": pop.get("city", {}).get("name") if isinstance(pop.get("city"), dict) else pop.get("city"),
            "state": pop.get("state", {}).get("name") if isinstance(pop.get("state"), dict) else pop.get("state"),
            "zip": pop.get("zip"),
            "country": pop.get("country", {}).get("name") if isinstance(pop.get("country"), dict) else pop.get("country"),
        },
        "office_address": {
            "city": office.get("city"),
            "state": office.get("state"),
            "zip": office.get("zipcode"),
        },
        "contacts": [
            {
                "name": c.get("fullName"),
                "email": c.get("email"),
                "phone": c.get("phone"),
                "title": c.get("title"),
                "type": c.get("type"),
            }
            for c in contacts
        ],
        "award": {
            "amount": award.get("amount"),
            "date": award.get("date"),
            "number": award.get("number"),
            "awardee_name": award.get("awardee", {}).get("name") if award.get("awardee") else None,
            "awardee_uei": award.get("awardee", {}).get("ueiSAM") if award.get("awardee") else None,
        } if award else None,
        "description_url": opp.get("description"),
        "resource_links": opp.get("resourceLinks", []),
        "ui_link": opp.get("uiLink"),
    }


@mcp.tool
async def search_by_naics(
    naics_code: str,
    posted_from: str | None = None,
    posted_to: str | None = None,
    state: str | None = None,
    limit: int = 50,
) -> dict:
    """
    Search opportunities by NAICS code (industry classification).

    Common NAICS codes:
    - 541511: Custom Computer Programming
    - 541512: Computer Systems Design
    - 541519: Other Computer Related Services
    - 541330: Engineering Services
    - 541611: Administrative Management Consulting
    - 541990: All Other Professional Services
    - 561210: Facilities Support Services
    - 541715: R&D in Physical/Engineering/Life Sciences

    Args:
        naics_code: NAICS code (up to 6 digits)
        posted_from: Start date (MM/dd/yyyy), defaults to 60 days ago
        posted_to: End date (MM/dd/yyyy), defaults to today
        state: Filter by state
        limit: Max results (default 50)

    Returns:
        Matching opportunities
    """
    if not posted_from:
        posted_from = format_date(60)
    if not posted_to:
        posted_to = format_date(0)

    return await search_opportunities(
        naics_code=naics_code,
        posted_from=posted_from,
        posted_to=posted_to,
        state=state,
        limit=limit,
    )


@mcp.tool
async def search_set_aside_opportunities(
    set_aside_type: str,
    title: str | None = None,
    naics_code: str | None = None,
    state: str | None = None,
    limit: int = 50,
) -> dict:
    """
    Search opportunities with specific set-aside requirements for small businesses.

    Set-aside types:
    - SBA: Total Small Business Set-Aside
    - 8A: 8(a) Set-Aside
    - 8AN: 8(a) Sole Source
    - HZC: HUBZone Set-Aside
    - HZS: HUBZone Sole Source
    - SDVOSBC: SDVOSB Set-Aside
    - SDVOSBS: SDVOSB Sole Source
    - WOSB: Women-Owned Small Business
    - WOSBSS: WOSB Sole Source
    - EDWOSB: Economically Disadvantaged WOSB
    - VSA: Veteran-Owned Small Business

    Args:
        set_aside_type: Set-aside code (see list above)
        title: Optional title search
        naics_code: Optional NAICS filter
        state: Optional state filter
        limit: Max results (default 50)

    Returns:
        Matching set-aside opportunities
    """
    return await search_opportunities(
        title=title,
        naics_code=naics_code,
        state=state,
        set_aside=set_aside_type,
        posted_from=format_date(60),
        posted_to=format_date(0),
        limit=limit,
    )


@mcp.tool
async def get_recent_awards(
    naics_code: str | None = None,
    state: str | None = None,
    days_back: int = 30,
    limit: int = 50,
) -> dict:
    """
    Get recent contract awards.

    Args:
        naics_code: Filter by NAICS code
        state: Filter by state
        days_back: How many days to look back (default 30)
        limit: Max results (default 50)

    Returns:
        Recent awards with amounts and awardee info
    """
    return await search_opportunities(
        naics_code=naics_code,
        state=state,
        procurement_type="a",
        posted_from=format_date(days_back),
        posted_to=format_date(0),
        limit=limit,
    )


@mcp.tool
async def get_sources_sought(
    title: str | None = None,
    naics_code: str | None = None,
    state: str | None = None,
    limit: int = 50,
) -> dict:
    """
    Get Sources Sought notices - early stage market research by agencies.
    These are good opportunities to get in early and influence requirements.

    Args:
        title: Optional title search
        naics_code: Filter by NAICS code
        state: Filter by state
        limit: Max results (default 50)

    Returns:
        Sources Sought notices
    """
    return await search_opportunities(
        title=title,
        naics_code=naics_code,
        state=state,
        procurement_type="r",
        posted_from=format_date(60),
        posted_to=format_date(0),
        limit=limit,
    )
