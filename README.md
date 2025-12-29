# SAM.gov MCP Server

An MCP (Model Context Protocol) server for interacting with the SAM.gov federal contract opportunities API.

## Tools

- **search_opportunities** - Search federal contract opportunities with filters for title, NAICS, state, set-aside type, etc.
- **get_opportunity_by_id** - Get detailed information about a specific opportunity
- **search_by_naics** - Search by NAICS industry code
- **search_set_aside_opportunities** - Find small business set-aside opportunities
- **get_recent_awards** - View recent contract awards
- **get_sources_sought** - Find early-stage market research notices

## Setup

1. Get a SAM.gov API key from [sam.gov](https://sam.gov) (Account Details page)
2. Copy `.env.example` to `.env` and add your API key
3. Install dependencies: `pip install -r requirements.txt`

## Deployment

Deploy to FastMCP Cloud:

```bash
fastmcp deploy sam_server.py
```

## Usage

Once deployed, connect this MCP server to your agent workflow to enable federal contract opportunity search.

## API Reference

See the [SAM.gov Get Opportunities Public API documentation](https://open.gsa.gov/api/get-opportunities-public-api/) for full details.
