#!/usr/bin/env python3
"""
heyreach MCP server -- HeyReach LinkedIn automation API tools for NewMo Labs.

Run via uv:  uv run server.py
Run direct:  python server.py  (requires: pip install mcp requests)

API key lives in .env as HEYREACH_API_KEY.
Rate limit: 300 requests/minute.
"""

import os
import time
from pathlib import Path
from typing import Optional

import requests
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Environment loading -- walks up from this file to find .env
# ---------------------------------------------------------------------------

def _load_env() -> None:
    current = Path(__file__).parent
    for _ in range(8):
        env_file = current / ".env"
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    k, v = k.strip(), v.strip()
                    if k not in os.environ:
                        os.environ[k] = v
            return
        current = current.parent


_load_env()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

HEYREACH_API_KEY: str = os.environ.get("HEYREACH_API_KEY", "")
HEYREACH_BASE = "https://api.heyreach.io/api/public"

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _req(
    method: str,
    path: str,
    params: Optional[dict] = None,
    json_body: Optional[dict] = None,
    retries: int = 3,
) -> dict:
    """Generic HTTP request with retry and rate-limit handling. Never raises."""
    url = f"{HEYREACH_BASE}{path}"
    headers = {
        "X-API-KEY": HEYREACH_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    for attempt in range(retries):
        try:
            r = requests.request(
                method,
                url,
                headers=headers,
                params=params,
                json=json_body,
                timeout=20,
            )
            if r.status_code in (200, 201):
                return r.json() if r.text.strip() else {"status": "ok"}
            if r.status_code == 429:
                time.sleep(10)
                continue
            try:
                body = r.json()
            except Exception:
                body = {"raw": r.text[:500]}
            return {"error": body, "status_code": r.status_code}
        except requests.RequestException as exc:
            if attempt == retries - 1:
                return {"error": str(exc), "status_code": 0}
            time.sleep(3)
    return {"error": "max retries exceeded", "status_code": 0}


# ---------------------------------------------------------------------------
# MCP server
# ---------------------------------------------------------------------------

mcp = FastMCP("heyreach")


# ===========================================================================
# AUTH
# ===========================================================================


@mcp.tool()
def heyreach_check_api_key() -> dict:
    """Verify the HeyReach API key is valid and the connection is working."""
    return _req("GET", "/auth/CheckApiKey")


# ===========================================================================
# CAMPAIGNS
# ===========================================================================


@mcp.tool()
def heyreach_list_campaigns(
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List all HeyReach campaigns with their status and basic stats.

    Returns campaign IDs, names, statuses (ACTIVE, PAUSED, COMPLETED, DRAFT),
    and performance numbers. Use page/page_size to paginate.
    """
    return _req("POST", "/campaign/GetAll", json_body={"page": page, "pageSize": page_size})


@mcp.tool()
def heyreach_get_campaign(campaign_id: int) -> dict:
    """Get full details for a single HeyReach campaign by its numeric ID."""
    return _req("GET", "/campaign/GetById", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_pause_campaign(campaign_id: int) -> dict:
    """Pause an active HeyReach campaign. Campaign must be in ACTIVE status."""
    return _req("POST", "/campaign/Pause", json_body={"campaignId": campaign_id})


@mcp.tool()
def heyreach_resume_campaign(campaign_id: int) -> dict:
    """Resume a paused HeyReach campaign."""
    return _req("POST", "/campaign/Resume", json_body={"campaignId": campaign_id})


@mcp.tool()
def heyreach_add_leads_to_campaign(
    campaign_id: int,
    list_id: int,
    leads: list,
) -> dict:
    """Add leads to an active HeyReach campaign.

    campaign_id: numeric HeyReach campaign ID (must be ACTIVE)
    list_id: the lead list ID to add these leads to
    leads: list of lead dicts. Each lead should include:
      - linkedInUrl: str (required) -- full LinkedIn profile URL
      - firstName: str
      - lastName: str
      - email: str
      - companyName: str
      - jobTitle: str
      - customFields: dict of any extra personalisation variables

    Example lead:
      {
        "linkedInUrl": "https://www.linkedin.com/in/johndoe",
        "firstName": "John",
        "lastName": "Doe",
        "companyName": "Acme Corp",
        "jobTitle": "VP Sales",
        "customFields": {"icebreaker": "Loved your post on..."}
      }
    """
    return _req(
        "POST",
        "/campaign/AddLeadsToCampaignV2",
        json_body={
            "campaignId": campaign_id,
            "listId": list_id,
            "leads": leads,
        },
    )


# ===========================================================================
# LEADS
# ===========================================================================


@mcp.tool()
def heyreach_get_lead(
    linkedin_url: Optional[str] = None,
    email: Optional[str] = None,
) -> dict:
    """Look up a HeyReach lead by LinkedIn URL or email address.

    At least one of linkedin_url or email must be provided.
    Returns the lead record including campaign membership and message history.
    """
    if not linkedin_url and not email:
        return {"error": "Provide at least one of linkedin_url or email."}
    body: dict = {}
    if linkedin_url:
        body["linkedInUrl"] = linkedin_url
    if email:
        body["email"] = email
    return _req("POST", "/lead/GetLead", json_body=body)


# ===========================================================================
# INBOX / CONVERSATIONS
# ===========================================================================


@mcp.tool()
def heyreach_get_conversations(
    page: int = 1,
    page_size: int = 20,
    campaign_id: Optional[int] = None,
    sender_linkedin_url: Optional[str] = None,
    has_reply: Optional[bool] = None,
) -> dict:
    """Read LinkedIn conversations from the HeyReach inbox.

    Returns conversation threads with lead info, latest message, timestamps,
    and which sender account / campaign the conversation belongs to.

    campaign_id: filter to a specific campaign
    sender_linkedin_url: filter to messages sent from a specific LinkedIn account
    has_reply: True to see only leads who replied; False for unanswered threads
    """
    body: dict = {"page": page, "pageSize": page_size}
    if campaign_id is not None:
        body["campaignId"] = campaign_id
    if sender_linkedin_url:
        body["senderLinkedInUrl"] = sender_linkedin_url
    if has_reply is not None:
        body["hasReply"] = has_reply
    return _req("POST", "/inbox/GetConversationsV2", json_body=body)


# ===========================================================================
# ANALYTICS
# ===========================================================================


@mcp.tool()
def heyreach_get_overall_stats(
    campaign_ids: Optional[list] = None,
) -> dict:
    """Get overall account performance stats: sent, accepted, replied, reply rate, etc.

    campaign_ids: optional list of campaign IDs to scope the stats.
    If omitted, returns stats across the entire account.
    """
    body: dict = {}
    if campaign_ids:
        body["campaignIds"] = campaign_ids
    return _req("POST", "/stats/GetOverallStats", json_body=body)


# ===========================================================================
# LEAD LISTS
# ===========================================================================


@mcp.tool()
def heyreach_list_lead_lists(
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List all lead lists in HeyReach with their IDs and lead counts.

    Use the list ID when adding leads to a campaign via heyreach_add_leads_to_campaign.
    """
    return _req("POST", "/list/GetAll", json_body={"page": page, "pageSize": page_size})


@mcp.tool()
def heyreach_create_lead_list(name: str) -> dict:
    """Create a new empty lead list in HeyReach.

    Returns the new list's ID. You can then add leads to a campaign using
    heyreach_add_leads_to_campaign with this list ID.
    """
    return _req("POST", "/list/CreateEmptyList", json_body={"name": name})


# ===========================================================================
# NETWORK
# ===========================================================================


@mcp.tool()
def heyreach_get_network_for_sender(sender_linkedin_url: str) -> dict:
    """Get 1st-degree LinkedIn network connections for a specific sender account.

    sender_linkedin_url: the full LinkedIn URL of the team member's connected account
    (e.g. 'https://www.linkedin.com/in/debbiem').

    Useful for checking who a sender is already connected to before adding leads,
    avoiding duplicate outreach to existing connections.
    """
    return _req(
        "POST",
        "/MyNetwork/GetMyNetworkForSender",
        json_body={"senderLinkedInUrl": sender_linkedin_url},
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
