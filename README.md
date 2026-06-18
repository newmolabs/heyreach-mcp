# heyreach-mcp

Full-coverage MCP server for the HeyReach LinkedIn automation API. Built for NewMo Labs.
Covers all 10 API groups with 50+ tools — complete parity with the official HeyReach CLI.

## Tools by group

### Auth (1)
| Tool | What it does |
|---|---|
| `heyreach_check_api_key` | Verify connection is working |

### Campaigns (13)
| Tool | What it does |
|---|---|
| `heyreach_campaigns_list` | List all campaigns with filters (status, keyword, sender) |
| `heyreach_campaigns_get` | Get full detail on one campaign |
| `heyreach_campaigns_create` | Create a campaign in DRAFT status with full config |
| `heyreach_campaigns_start` | Activate a DRAFT campaign |
| `heyreach_campaigns_pause` | Pause a running campaign |
| `heyreach_campaigns_resume` | Resume a paused campaign |
| `heyreach_campaigns_add_leads` | Add leads to a campaign (up to 100/call) |
| `heyreach_campaigns_get_leads` | Get leads from a campaign with analytics |
| `heyreach_campaigns_stop_lead` | Stop a specific lead's progression |
| `heyreach_campaigns_get_sequence` | Get the campaign's automation sequence |
| `heyreach_campaigns_update_settings` | Update name, list, exclusion rules |
| `heyreach_campaigns_update_sequence` | Fully replace campaign automation sequence |
| `heyreach_campaigns_update_accounts` | Replace sender LinkedIn accounts |
| `heyreach_campaigns_update_schedule` | Replace campaign schedule/timezone |
| `heyreach_campaigns_get_for_lead` | See which campaigns a lead is enrolled in |

### Inbox (4)
| Tool | What it does |
|---|---|
| `heyreach_inbox_list` | List conversations with rich filters (seen/unseen, search, tags) |
| `heyreach_inbox_get` | Get full conversation thread with all messages |
| `heyreach_inbox_send` | Send a message into a conversation |
| `heyreach_inbox_set_seen` | Mark conversation read/unread |

### LinkedIn Accounts (2)
| Tool | What it does |
|---|---|
| `heyreach_accounts_list` | List all connected LinkedIn sender accounts |
| `heyreach_accounts_get` | Get a specific sender account by ID |

### Lists (9)
| Tool | What it does |
|---|---|
| `heyreach_lists_list` | List all lead/company lists |
| `heyreach_lists_get` | Get a specific list by ID |
| `heyreach_lists_create` | Create a new empty list (USER_LIST or COMPANY_LIST) |
| `heyreach_lists_get_leads` | Get leads from a list with filters |
| `heyreach_lists_add_leads` | Add leads to a list (up to 100/call) |
| `heyreach_lists_delete_leads` | Delete leads from a list by member ID |
| `heyreach_lists_delete_leads_by_url` | Delete leads from a list by LinkedIn URL |
| `heyreach_lists_get_companies` | Get companies from a company list |
| `heyreach_lists_get_for_lead` | See which lists a lead belongs to |

### Stats (1)
| Tool | What it does |
|---|---|
| `heyreach_stats_overview` | Account/campaign stats with day-by-day breakdown |

### Leads (4)
| Tool | What it does |
|---|---|
| `heyreach_leads_get` | Get full lead details by LinkedIn URL |
| `heyreach_leads_add_tags` | Add tags to a lead (preserves existing) |
| `heyreach_leads_get_tags` | Get all tags on a lead |
| `heyreach_leads_replace_tags` | Replace all tags on a lead |

### Lead Tags (1)
| Tool | What it does |
|---|---|
| `heyreach_lead_tags_create` | Create new workspace tags with colors |

### Network (2)
| Tool | What it does |
|---|---|
| `heyreach_network_list` | List 1st-degree connections for a sender |
| `heyreach_network_check` | Check if a lead is connected to a sender |

### Webhooks (5)
| Tool | What it does |
|---|---|
| `heyreach_webhooks_list` | List all webhooks |
| `heyreach_webhooks_get` | Get a specific webhook |
| `heyreach_webhooks_create` | Create a webhook for any HeyReach event |
| `heyreach_webhooks_update` | Update a webhook |
| `heyreach_webhooks_delete` | Delete a webhook |

### Org Management (5)
| Tool | What it does |
|---|---|
| `heyreach_org_workspaces` | List all org workspaces |
| `heyreach_org_users` | List all org users |
| `heyreach_org_get_user` | Get a specific user |
| `heyreach_org_workspace_users` | List users in a workspace |
| `heyreach_org_api_keys` | List all API keys |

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

### 5. Verify

Ask Claude: *"Check if HeyReach is connected"* or *"List my HeyReach campaigns."*

## Rate limits

HeyReach allows 300 requests/minute. The server retries automatically on 429s with a 10-second backoff.
