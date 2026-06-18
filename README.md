# heyreach-mcp

MCP server for the HeyReach LinkedIn automation API. Built for NewMo Labs.

## What it does

Exposes HeyReach's API as Claude tools so you can manage LinkedIn outreach campaigns
conversationally — no clicking through the HeyReach UI.

## Available tools

| Tool | What it does |
|---|---|
| `heyreach_check_api_key` | Verify connection is working |
| `heyreach_list_campaigns` | List all campaigns with status and stats |
| `heyreach_get_campaign` | Get full detail on a campaign |
| `heyreach_pause_campaign` | Pause an active campaign |
| `heyreach_resume_campaign` | Resume a paused campaign |
| `heyreach_add_leads_to_campaign` | Add leads to an active campaign |
| `heyreach_get_lead` | Look up a lead by LinkedIn URL or email |
| `heyreach_get_conversations` | Read inbox / LinkedIn conversations |
| `heyreach_get_overall_stats` | Account-wide performance stats |
| `heyreach_list_lead_lists` | List all lead lists |
| `heyreach_create_lead_list` | Create a new empty lead list |
| `heyreach_get_network_for_sender` | See who a sender is connected to |

## What the API does NOT support yet

- Sending direct messages outside a campaign
- Creating campaigns programmatically
- Reading/writing message templates

## Setup

### 1. Get your API key

HeyReach dashboard → Settings → API → copy your key.

### 2. Create your .env file

```bash
cp .env.example .env
# edit .env and paste your key
```

### 3. Install dependencies

```bash
pip install mcp requests
# or with uv:
uv pip install mcp requests
```

### 4. Add to Claude Code settings

In `~/.claude/settings.json`, under `mcpServers`:

```json
"heyreach": {
  "command": "python3",
  "args": ["/path/to/heyreach-mcp/server.py"]
}
```

### 5. Test it

Ask Claude: *"Check if HeyReach is connected"* or *"List my HeyReach campaigns."*

## Rate limits

HeyReach allows 300 requests/minute. The server retries automatically on 429s.
