#!/usr/bin/env python3
"""
heyreach MCP server -- Full HeyReach LinkedIn automation API for NewMo Labs.

Covers all 10 API groups:
  campaigns, inbox, linkedin accounts, lists, stats,
  leads, lead tags, webhooks, network, org management

Run:  python server.py  (requires: pip install mcp requests)
      uv run server.py

API key in .env as HEYREACH_API_KEY.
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
BASE = "https://api.heyreach.io/api/public"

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
    headers = {
        "X-API-KEY": HEYREACH_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    for attempt in range(retries):
        try:
            r = requests.request(
                method,
                f"{BASE}{path}",
                headers=headers,
                params=params,
                json=json_body,
                timeout=20,
            )
            if r.status_code in (200, 201, 204):
                if not r.text.strip():
                    return {"status": "ok"}
                try:
                    return r.json()
                except Exception:
                    return {"status": "ok", "raw": r.text[:200]}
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
def heyreach_campaigns_list(
    offset: int = 0,
    limit: int = 100,
    keyword: Optional[str] = None,
    statuses: Optional[str] = None,
    account_ids: Optional[str] = None,
) -> dict:
    """List all HeyReach campaigns with pagination and optional filters.

    statuses: comma-separated — DRAFT, IN_PROGRESS, PAUSED, FINISHED, CANCELED, FAILED, STARTING, SCHEDULED
    account_ids: comma-separated LinkedIn account IDs to filter by sender
    """
    body: dict = {"offset": offset, "limit": limit}
    if keyword:
        body["keyword"] = keyword
    if statuses:
        body["statuses"] = [s.strip() for s in statuses.split(",")]
    if account_ids:
        body["accountIds"] = [int(x.strip()) for x in account_ids.split(",")]
    return _req("POST", "/campaign/GetAll", json_body=body)


@mcp.tool()
def heyreach_campaigns_get(campaign_id: int) -> dict:
    """Get full details for a single HeyReach campaign by its numeric ID."""
    return _req("GET", "/campaign/GetById", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_campaigns_create(
    name: str,
    list_id: int,
    account_ids: str,
    exclude_contacted_other_campaigns: bool = False,
    exclude_other_acc_conversations: bool = False,
    exclude_sender_contacted: bool = False,
    exclude_list_id: Optional[int] = None,
    schedule_json: Optional[str] = None,
    sequence_json: Optional[str] = None,
) -> dict:
    """Create a fully configured campaign in DRAFT status. Call heyreach_campaigns_start to activate.

    name: campaign name, 1-50 chars
    list_id: lead list ID (must be USER_LIST type)
    account_ids: comma-separated LinkedIn sender account IDs
    schedule_json: CampaignScheduleApiDto JSON — defaults to Mon-Fri 09:00-17:00 UTC if omitted
      Example: '{"dailyStartTime":"09:00:00","dailyEndTime":"17:00:00","timeZoneId":"America/New_York"}'
    sequence_json: PublicSequenceNodeDto JSON — the root automation tree (omit the implicit START node)
      Example: '{"nodeType":"CONNECTION_REQUEST","payload":{"messages":["Hi {{firstName}}"]},"conditionalNode":{"nodeType":"END"},"unconditionalNode":{"nodeType":"END"}}'
    """
    import json
    body: dict = {
        "name": name,
        "linkedInUserListId": list_id,
        "linkedInAccountIds": [int(x.strip()) for x in account_ids.split(",")],
        "excludeContactedFromOtherCampaigns": exclude_contacted_other_campaigns,
        "excludeHasOtherAccConversations": exclude_other_acc_conversations,
        "excludeContactedFromSenderInOtherCampaign": exclude_sender_contacted,
    }
    if exclude_list_id is not None:
        body["excludeListId"] = exclude_list_id
    if schedule_json:
        body["schedule"] = json.loads(schedule_json)
    if sequence_json:
        body["sequence"] = json.loads(sequence_json)
    return _req("POST", "/campaign/Create", json_body=body)


@mcp.tool()
def heyreach_campaigns_start(campaign_id: int) -> dict:
    """Activate a DRAFT campaign (DRAFT -> IN_PROGRESS). Use heyreach_campaigns_resume for PAUSED."""
    return _req("POST", "/campaign/StartCampaign", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_campaigns_pause(campaign_id: int) -> dict:
    """Pause a running campaign."""
    return _req("POST", "/campaign/Pause", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_campaigns_resume(campaign_id: int) -> dict:
    """Resume a paused campaign."""
    return _req("POST", "/campaign/Resume", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_campaigns_add_leads(
    campaign_id: int,
    account_lead_pairs_json: str,
    resume_if_finished: bool = False,
    resume_if_paused: bool = False,
) -> dict:
    """Add leads to a campaign. Up to 100 leads per call.

    account_lead_pairs_json: JSON array of accountLeadPair objects.
    Each pair maps a sender account to a lead:
    [
      {
        "lead": {
          "firstName": "Jane",
          "lastName": "Doe",
          "profileUrl": "https://linkedin.com/in/janedoe",
          "email": "jane@example.com",
          "companyName": "Acme Corp",
          "position": "VP Sales",
          "customUserFields": [{"fieldName": "icebreaker", "fieldValue": "Loved your post on..."}]
        }
      }
    ]
    Omit accountId in each pair to let HeyReach auto-assign across campaign senders.
    """
    import json
    body: dict = {
        "campaignId": campaign_id,
        "accountLeadPairs": json.loads(account_lead_pairs_json),
    }
    if resume_if_finished:
        body["resumeFinishedCampaign"] = True
    if resume_if_paused:
        body["resumePausedCampaign"] = True
    return _req("POST", "/campaign/AddLeadsToCampaignV2", json_body=body)


@mcp.tool()
def heyreach_campaigns_get_leads(
    campaign_id: int,
    offset: int = 0,
    limit: int = 100,
    time_from: Optional[str] = None,
    time_to: Optional[str] = None,
    time_filter: Optional[str] = None,
) -> dict:
    """Get leads from a campaign with their analytics.

    time_filter: CreationTime | Everywhere | LastActionTakenTime | FailedTime | LastActionTakenOrFailedTime
    time_from/time_to: ISO 8601 date strings
    """
    body: dict = {"campaignId": campaign_id, "offset": offset, "limit": limit}
    if time_from:
        body["timeFrom"] = time_from
    if time_to:
        body["timeTo"] = time_to
    if time_filter:
        body["timeFilter"] = time_filter
    return _req("POST", "/campaign/GetLeadsFromCampaign", json_body=body)


@mcp.tool()
def heyreach_campaigns_stop_lead(
    campaign_id: int,
    lead_url: Optional[str] = None,
    lead_member_id: Optional[str] = None,
) -> dict:
    """Stop a specific lead's progression in a campaign. Provide lead_url OR lead_member_id."""
    if not lead_url and not lead_member_id:
        return {"error": "Provide at least one of lead_url or lead_member_id."}
    body: dict = {"campaignId": campaign_id}
    if lead_url:
        body["leadUrl"] = lead_url
    if lead_member_id:
        body["leadMemberId"] = lead_member_id
    return _req("POST", "/campaign/StopLeadInCampaign", json_body=body)


@mcp.tool()
def heyreach_campaigns_get_sequence(campaign_id: int) -> dict:
    """Get the current automation sequence (workflow) of a campaign as a PublicSequenceNodeDto.
    The result is directly compatible with heyreach_campaigns_update_sequence."""
    return _req("GET", "/campaign/GetCampaignSequence", params={"campaignId": campaign_id})


@mcp.tool()
def heyreach_campaigns_update_settings(
    campaign_id: int,
    name: str,
    list_id: int,
    exclude_contacted_other_campaigns: bool = False,
    exclude_other_acc_conversations: bool = False,
    exclude_sender_contacted: bool = False,
    exclude_list_id: Optional[int] = None,
) -> dict:
    """Update campaign name, lead list, and exclusion settings.
    Not allowed on ACTIVE or COMPLETED campaigns. SCHEDULED campaigns revert to DRAFT."""
    body: dict = {
        "campaignId": campaign_id,
        "name": name,
        "linkedInUserListId": list_id,
        "excludeContactedFromOtherCampaigns": exclude_contacted_other_campaigns,
        "excludeHasOtherAccConversations": exclude_other_acc_conversations,
        "excludeContactedFromSenderInOtherCampaign": exclude_sender_contacted,
    }
    if exclude_list_id is not None:
        body["excludeListId"] = exclude_list_id
    return _req("POST", "/campaign/UpdateSettings", json_body=body)


@mcp.tool()
def heyreach_campaigns_update_sequence(campaign_id: int, sequence_json: str) -> dict:
    """Fully replace a campaign's automation sequence. For PAUSED campaigns, existing lead states are preserved.
    Not allowed on ACTIVE or COMPLETED campaigns. SCHEDULED campaigns revert to DRAFT.

    sequence_json: PublicSequenceNodeDto JSON (root node; omit the implicit START node).
    Example: '{"nodeType":"CONNECTION_REQUEST","payload":{"messages":["Hi {{firstName}}"]},"conditionalNode":{"nodeType":"END"},"unconditionalNode":{"nodeType":"END"}}'
    """
    import json
    body: dict = {
        "campaignId": campaign_id,
        "sequence": json.loads(sequence_json),
    }
    return _req("POST", "/campaign/UpdateSequence", json_body=body)


@mcp.tool()
def heyreach_campaigns_update_accounts(campaign_id: int, account_ids: str) -> dict:
    """Replace the entire list of LinkedIn sender accounts on a campaign (full replacement, not merge).
    Not allowed on ACTIVE or COMPLETED campaigns. SCHEDULED campaigns revert to DRAFT.

    account_ids: comma-separated LinkedIn sender account IDs
    """
    body: dict = {
        "campaignId": campaign_id,
        "linkedInAccountIds": [int(x.strip()) for x in account_ids.split(",")],
    }
    return _req("POST", "/campaign/UpdateAccounts", json_body=body)


@mcp.tool()
def heyreach_campaigns_update_schedule(campaign_id: int, schedule_json: str) -> dict:
    """Replace a campaign's schedule (daily window, days, timezone, optional start/end dates).
    Not allowed on ACTIVE or COMPLETED campaigns. SCHEDULED campaigns revert to DRAFT.

    schedule_json: CampaignScheduleApiDto JSON.
    Examples:
      '{"dailyStartTime":"09:00:00","dailyEndTime":"17:00:00","timeZoneId":"America/New_York"}'
      '{"dailyStartTime":"08:00:00","dailyEndTime":"18:00:00","timeZoneId":"Europe/London","enabledSaturday":true}'
    """
    import json
    body: dict = {
        "campaignId": campaign_id,
        "schedule": json.loads(schedule_json),
    }
    return _req("POST", "/campaign/UpdateSchedule", json_body=body)


@mcp.tool()
def heyreach_campaigns_get_for_lead(
    profile_url: Optional[str] = None,
    email: Optional[str] = None,
    linkedin_id: Optional[str] = None,
    offset: int = 0,
    limit: int = 100,
) -> dict:
    """Get all campaigns a specific lead is enrolled in. Provide at least one identifier."""
    if not profile_url and not email and not linkedin_id:
        return {"error": "Provide at least one of profile_url, email, or linkedin_id."}
    body: dict = {"offset": offset, "limit": limit}
    if profile_url:
        body["profileUrl"] = profile_url
    if email:
        body["email"] = email
    if linkedin_id:
        body["linkedinId"] = linkedin_id
    return _req("POST", "/campaign/GetCampaignsForLead", json_body=body)


# ===========================================================================
# INBOX / CONVERSATIONS
# ===========================================================================


@mcp.tool()
def heyreach_inbox_list(
    offset: int = 0,
    limit: int = 100,
    account_ids: Optional[str] = None,
    campaign_ids: Optional[str] = None,
    search: Optional[str] = None,
    lead_linkedin_id: Optional[str] = None,
    lead_profile_url: Optional[str] = None,
    tags: Optional[str] = None,
    seen: Optional[bool] = None,
) -> dict:
    """List LinkedIn conversations from the HeyReach inbox with rich filtering.

    account_ids: comma-separated LinkedIn account IDs to filter by sender
    campaign_ids: comma-separated campaign IDs
    search: text to search across conversations
    seen: True for read conversations, False for unread
    tags: comma-separated lead tag names
    """
    filters: dict = {}
    if account_ids:
        filters["linkedInAccountIds"] = [int(x.strip()) for x in account_ids.split(",")]
    if campaign_ids:
        filters["campaignIds"] = [int(x.strip()) for x in campaign_ids.split(",")]
    if search:
        filters["searchString"] = search
    if lead_linkedin_id:
        filters["leadLinkedInId"] = lead_linkedin_id
    if lead_profile_url:
        filters["leadProfileUrl"] = lead_profile_url
    if tags:
        filters["tags"] = [t.strip() for t in tags.split(",")]
    if seen is not None:
        filters["seen"] = seen
    return _req("POST", "/inbox/GetConversationsV2", json_body={"offset": offset, "limit": limit, "filters": filters})


@mcp.tool()
def heyreach_inbox_get(account_id: int, conversation_id: str) -> dict:
    """Get a full LinkedIn conversation thread including all messages.

    account_id: the LinkedIn sender account ID
    conversation_id: the conversation ID (from heyreach_inbox_list results)
    """
    return _req("GET", f"/inbox/GetChatroom/{account_id}/{conversation_id}")


@mcp.tool()
def heyreach_inbox_send(
    conversation_id: str,
    linkedin_account_id: int,
    message: str,
    subject: Optional[str] = None,
) -> dict:
    """Send a message into a LinkedIn conversation.

    conversation_id: the conversation ID (from heyreach_inbox_list)
    linkedin_account_id: the sender LinkedIn account ID
    message: the text to send
    subject: optional subject line (for InMail)
    """
    body: dict = {
        "conversationId": conversation_id,
        "linkedInAccountId": linkedin_account_id,
        "message": message,
    }
    if subject:
        body["subject"] = subject
    return _req("POST", "/inbox/SendMessage", json_body=body)


@mcp.tool()
def heyreach_inbox_set_seen(
    conversation_id: str,
    linkedin_account_id: int,
    seen: bool,
) -> dict:
    """Mark a LinkedIn conversation as read (seen=True) or unread (seen=False)."""
    return _req("POST", "/inbox/SetSeenStatus", json_body={
        "conversationId": conversation_id,
        "linkedInAccountId": linkedin_account_id,
        "seen": seen,
    })


# ===========================================================================
# LINKEDIN ACCOUNTS
# ===========================================================================


@mcp.tool()
def heyreach_accounts_list(
    offset: int = 0,
    limit: int = 100,
    keyword: Optional[str] = None,
) -> dict:
    """List all connected LinkedIn sender accounts in the HeyReach workspace.
    Returns account IDs, names, status (connected/disconnected), and daily limits."""
    body: dict = {"offset": offset, "limit": limit}
    if keyword:
        body["keyword"] = keyword
    return _req("POST", "/li_account/GetAll", json_body=body)


@mcp.tool()
def heyreach_accounts_get(account_id: int) -> dict:
    """Get full details for a specific connected LinkedIn account by its numeric ID."""
    return _req("GET", "/li_account/GetById", params={"accountId": account_id})


# ===========================================================================
# LEAD LISTS
# ===========================================================================


@mcp.tool()
def heyreach_lists_list(
    offset: int = 0,
    limit: int = 100,
    keyword: Optional[str] = None,
    list_type: Optional[str] = None,
    campaign_ids: Optional[str] = None,
) -> dict:
    """List all lead and company lists in HeyReach.

    list_type: USER_LIST or COMPANY_LIST (omit for both)
    campaign_ids: comma-separated campaign IDs to filter lists used by specific campaigns
    """
    body: dict = {"offset": offset, "limit": limit}
    if keyword:
        body["keyword"] = keyword
    if list_type:
        body["listType"] = list_type
    if campaign_ids:
        body["campaignIds"] = [int(x.strip()) for x in campaign_ids.split(",")]
    return _req("POST", "/list/GetAll", json_body=body)


@mcp.tool()
def heyreach_lists_get(list_id: int) -> dict:
    """Get details for a specific lead or company list by its numeric ID."""
    return _req("GET", "/list/GetById", params={"listId": list_id})


@mcp.tool()
def heyreach_lists_create(name: str, list_type: str = "USER_LIST") -> dict:
    """Create a new empty lead or company list.

    list_type: USER_LIST (default, for people) or COMPANY_LIST
    Returns the new list's ID — use it with heyreach_lists_add_leads or heyreach_campaigns_create.
    """
    return _req("POST", "/list/CreateEmptyList", json_body={"name": name, "type": list_type})


@mcp.tool()
def heyreach_lists_get_leads(
    list_id: int,
    offset: int = 0,
    limit: int = 100,
    keyword: Optional[str] = None,
    lead_profile_url: Optional[str] = None,
    lead_linkedin_id: Optional[str] = None,
    created_from: Optional[str] = None,
    created_to: Optional[str] = None,
) -> dict:
    """Get leads from a lead list. Up to 1000 per request.

    created_from/created_to: ISO 8601 date strings for filtering by creation date
    """
    body: dict = {"listId": list_id, "offset": offset, "limit": limit}
    if keyword:
        body["keyword"] = keyword
    if lead_profile_url:
        body["leadProfileUrl"] = lead_profile_url
    if lead_linkedin_id:
        body["leadLinkedInId"] = lead_linkedin_id
    if created_from:
        body["createdFrom"] = created_from
    if created_to:
        body["createdTo"] = created_to
    return _req("POST", "/list/GetLeadsFromList", json_body=body)


@mcp.tool()
def heyreach_lists_add_leads(list_id: int, leads_json: str) -> dict:
    """Add leads to a lead list. Up to 100 per request.

    leads_json: JSON array of lead objects. Each lead:
    [
      {
        "firstName": "Jane",
        "lastName": "Doe",
        "profileUrl": "https://linkedin.com/in/janedoe",
        "email": "jane@example.com",
        "companyName": "Acme Corp",
        "position": "VP Sales"
      }
    ]
    """
    import json
    return _req("POST", "/list/AddLeadsToListV2", json_body={"listId": list_id, "leads": json.loads(leads_json)})


@mcp.tool()
def heyreach_lists_delete_leads(list_id: int, member_ids: str) -> dict:
    """Delete leads from a list by their LinkedIn member IDs (comma-separated)."""
    return _req("DELETE", "/list/DeleteLeadsFromList", json_body={
        "listId": list_id,
        "leadMemberIds": [x.strip() for x in member_ids.split(",")],
    })


@mcp.tool()
def heyreach_lists_delete_leads_by_url(list_id: int, profile_urls: str) -> dict:
    """Delete leads from a list by their LinkedIn profile URLs (comma-separated)."""
    return _req("DELETE", "/list/DeleteLeadsFromListByProfileUrl", json_body={
        "listId": list_id,
        "profileUrls": [x.strip() for x in profile_urls.split(",")],
    })


@mcp.tool()
def heyreach_lists_get_companies(
    list_id: int,
    offset: int = 0,
    limit: int = 100,
    keyword: Optional[str] = None,
) -> dict:
    """Get companies from a COMPANY_LIST. Up to 1000 per request."""
    body: dict = {"listId": list_id, "offset": offset, "limit": limit}
    if keyword:
        body["keyword"] = keyword
    return _req("POST", "/list/GetCompaniesFromList", json_body=body)


@mcp.tool()
def heyreach_lists_get_for_lead(
    profile_url: Optional[str] = None,
    email: Optional[str] = None,
    linkedin_id: Optional[str] = None,
    offset: int = 0,
    limit: int = 100,
) -> dict:
    """Get all lists a specific lead belongs to. Provide at least one identifier."""
    if not profile_url and not email and not linkedin_id:
        return {"error": "Provide at least one of profile_url, email, or linkedin_id."}
    body: dict = {"offset": offset, "limit": limit}
    if profile_url:
        body["profileUrl"] = profile_url
    if email:
        body["email"] = email
    if linkedin_id:
        body["linkedinId"] = linkedin_id
    return _req("POST", "/list/GetListsForLead", json_body=body)


# ===========================================================================
# STATS / ANALYTICS
# ===========================================================================


@mcp.tool()
def heyreach_stats_overview(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    account_ids: Optional[str] = None,
    campaign_ids: Optional[str] = None,
) -> dict:
    """Get overall performance stats with day-by-day breakdown.

    start_date/end_date: ISO 8601 (defaults to last 30 days)
    account_ids: comma-separated LinkedIn account IDs (empty = all accounts)
    campaign_ids: comma-separated campaign IDs (empty = all campaigns)

    Returns: sent, connection requests accepted, messages sent, replies, reply rate, etc.
    """
    import datetime
    now = datetime.datetime.utcnow()
    thirty_days_ago = now - datetime.timedelta(days=30)
    body: dict = {
        "startDate": start_date or thirty_days_ago.isoformat() + "Z",
        "endDate": end_date or now.isoformat() + "Z",
        "accountIds": [int(x.strip()) for x in account_ids.split(",")] if account_ids else [],
        "campaignIds": [int(x.strip()) for x in campaign_ids.split(",")] if campaign_ids else [],
    }
    return _req("POST", "/stats/GetOverallStats", json_body=body)


# ===========================================================================
# LEADS
# ===========================================================================


@mcp.tool()
def heyreach_leads_get(profile_url: str) -> dict:
    """Get full lead details by LinkedIn profile URL.
    Returns campaign membership, tag history, and all stored profile data."""
    return _req("POST", "/lead/GetLead", json_body={"profileUrl": profile_url})


@mcp.tool()
def heyreach_leads_add_tags(
    tags: str,
    profile_url: Optional[str] = None,
    linkedin_id: Optional[str] = None,
    create_if_missing: bool = True,
) -> dict:
    """Add tags to a lead without removing existing tags. Provide profile_url OR linkedin_id.

    tags: comma-separated tag names
    create_if_missing: if True, creates tags that don't exist yet (default True)
    """
    if not profile_url and not linkedin_id:
        return {"error": "Provide at least one of profile_url or linkedin_id."}
    body: dict = {
        "tags": [t.strip() for t in tags.split(",")],
        "createTagIfNotExisting": create_if_missing,
    }
    if profile_url:
        body["leadProfileUrl"] = profile_url
    if linkedin_id:
        body["leadLinkedInId"] = linkedin_id
    return _req("POST", "/lead/AddTags", json_body=body)


@mcp.tool()
def heyreach_leads_get_tags(profile_url: str) -> dict:
    """Get all tags on a lead, returned alphabetically sorted."""
    return _req("POST", "/lead/GetTags", json_body={"profileUrl": profile_url})


@mcp.tool()
def heyreach_leads_replace_tags(
    tags: str,
    profile_url: Optional[str] = None,
    linkedin_id: Optional[str] = None,
    create_if_missing: bool = True,
) -> dict:
    """Remove all existing tags from a lead and replace with new ones. Provide profile_url OR linkedin_id.

    tags: comma-separated tag names (these replace all existing tags)
    """
    if not profile_url and not linkedin_id:
        return {"error": "Provide at least one of profile_url or linkedin_id."}
    body: dict = {
        "tags": [t.strip() for t in tags.split(",")],
        "createTagIfNotExisting": create_if_missing,
    }
    if profile_url:
        body["leadProfileUrl"] = profile_url
    if linkedin_id:
        body["leadLinkedInId"] = linkedin_id
    return _req("POST", "/lead/ReplaceTags", json_body=body)


# ===========================================================================
# LEAD TAGS (workspace tag management)
# ===========================================================================


@mcp.tool()
def heyreach_lead_tags_create(tags_json: str) -> dict:
    """Create one or more tags in the HeyReach workspace.

    tags_json: JSON array of tag objects.
    Colors: Blue, Green, Purple, Pink, Red, Cyan, Yellow, Orange
    Example: '[{"displayName":"Hot Lead","color":"Red"},{"displayName":"VIP","color":"Purple"}]'
    """
    import json
    return _req("POST", "/lead_tags/CreateTags", json_body={"tags": json.loads(tags_json)})


# ===========================================================================
# NETWORK
# ===========================================================================


@mcp.tool()
def heyreach_network_list(
    sender_id: int,
    page_number: int = 1,
    page_size: int = 100,
) -> dict:
    """Get paginated 1st-degree LinkedIn connections for a sender account.

    sender_id: the numeric HeyReach LinkedIn account ID of the sender
    Useful for checking who a sender is already connected to before starting outreach.
    """
    return _req("POST", "/MyNetwork/GetMyNetworkForSender", json_body={
        "senderId": sender_id,
        "pageNumber": page_number,
        "pageSize": page_size,
    })


@mcp.tool()
def heyreach_network_check(
    sender_account_id: int,
    lead_profile_url: Optional[str] = None,
    lead_linkedin_id: Optional[str] = None,
) -> dict:
    """Check if a specific lead is a 1st-degree connection of a sender account.
    Provide lead_profile_url OR lead_linkedin_id."""
    if not lead_profile_url and not lead_linkedin_id:
        return {"error": "Provide at least one of lead_profile_url or lead_linkedin_id."}
    body: dict = {"senderAccountId": sender_account_id}
    if lead_profile_url:
        body["leadProfileUrl"] = lead_profile_url
    if lead_linkedin_id:
        body["leadLinkedInId"] = lead_linkedin_id
    return _req("POST", "/MyNetwork/IsConnection", json_body=body)


# ===========================================================================
# WEBHOOKS
# ===========================================================================


@mcp.tool()
def heyreach_webhooks_list(offset: int = 0, limit: int = 100) -> dict:
    """List all configured HeyReach webhooks."""
    return _req("POST", "/webhooks/GetAllWebhooks", json_body={"offset": offset, "limit": limit})


@mcp.tool()
def heyreach_webhooks_get(webhook_id: int) -> dict:
    """Get details for a specific webhook by its numeric ID."""
    return _req("GET", "/webhooks/GetWebhookById", params={"webhookId": webhook_id})


@mcp.tool()
def heyreach_webhooks_create(
    name: str,
    url: str,
    event_type: str,
    campaign_ids: Optional[str] = None,
) -> dict:
    """Create a webhook to receive HeyReach events at a URL.

    event_type options:
      CONNECTION_REQUEST_SENT, CONNECTION_REQUEST_ACCEPTED,
      MESSAGE_SENT, MESSAGE_REPLY_RECEIVED,
      INMAIL_SENT, INMAIL_REPLY_RECEIVED,
      EVERY_MESSAGE_REPLY_RECEIVED,
      FOLLOW_SENT, LIKED_POST, VIEWED_PROFILE,
      CAMPAIGN_COMPLETED, LEAD_TAG_UPDATED

    campaign_ids: comma-separated campaign IDs to scope the webhook (empty = all campaigns)
    """
    body: dict = {"webhookName": name, "webhookUrl": url, "eventType": event_type}
    if campaign_ids:
        body["campaignIds"] = [int(x.strip()) for x in campaign_ids.split(",")]
    return _req("POST", "/webhooks/CreateWebhook", json_body=body)


@mcp.tool()
def heyreach_webhooks_update(
    webhook_id: int,
    name: Optional[str] = None,
    url: Optional[str] = None,
    event_type: Optional[str] = None,
    campaign_ids: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> dict:
    """Update an existing webhook. Only the fields you provide will change."""
    body: dict = {}
    if name is not None:
        body["webhookName"] = name
    if url is not None:
        body["webhookUrl"] = url
    if event_type is not None:
        body["eventType"] = event_type
    if campaign_ids is not None:
        body["campaignIds"] = [int(x.strip()) for x in campaign_ids.split(",")]
    if is_active is not None:
        body["isActive"] = is_active
    return _req("PATCH", "/webhooks/UpdateWebhook", params={"webhookId": webhook_id}, json_body=body)


@mcp.tool()
def heyreach_webhooks_delete(webhook_id: int) -> dict:
    """Permanently delete a webhook by its numeric ID."""
    return _req("DELETE", "/webhooks/DeleteWebhook", params={"webhookId": webhook_id})


# ===========================================================================
# ORG MANAGEMENT
# ===========================================================================


@mcp.tool()
def heyreach_org_workspaces(offset: int = 0, limit: int = 100) -> dict:
    """List all workspaces in the HeyReach organization."""
    return _req("POST", "/organization/GetWorkspaces", json_body={"offset": offset, "limit": limit})


@mcp.tool()
def heyreach_org_users(offset: int = 0, limit: int = 100) -> dict:
    """List all users in the HeyReach organization."""
    return _req("POST", "/organization/GetUsers", json_body={"offset": offset, "limit": limit})


@mcp.tool()
def heyreach_org_get_user(user_id: int) -> dict:
    """Get details for a specific org user by their numeric ID."""
    return _req("GET", "/organization/GetUserById", params={"userId": user_id})


@mcp.tool()
def heyreach_org_workspace_users(workspace_id: int, offset: int = 0, limit: int = 100) -> dict:
    """List all users in a specific workspace."""
    return _req("POST", "/organization/GetWorkspaceUsers", json_body={
        "workspaceId": workspace_id, "offset": offset, "limit": limit,
    })


@mcp.tool()
def heyreach_org_api_keys(offset: int = 0, limit: int = 100) -> dict:
    """List all API keys in the organization."""
    return _req("POST", "/organization/GetApiKeys", json_body={"offset": offset, "limit": limit})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
