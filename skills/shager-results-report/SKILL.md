---
name: shager-results-report
description: "Read how social posts did with Shager and turn it into a report: views, likes, comments, shares, saves, link clicks and follower growth per post, account and network. Use when a person asks how their posts or accounts performed, what worked, when to post, or wants a report for a client."
---

# Results and reports with Shager

MCP server: `https://app.shager.ai/api/mcp` (OAuth sign-in; the person approves). Everything here only reads.

## Where the numbers are

- `get_post`: one post, per account: delivery state and its numbers.
- `get_analytics`: views, likes, comments, shares, saves, link clicks and followers, per account, network and post.
- `get_insights`: what stood out in a period.
- `list_account_posts`: an account's own posts on the network, with their numbers.
- `get_best_times`: each account's best hours of the week and where that comes from (its own posts, its audience's clicks, or a published study).
- `get_client_report`: the report a client sees for a workspace.

## Writing the report

1. `whoami`, then `list_workspaces`: pick the workspace (a client or a brand).
2. Pull the period the person asked for. Compare like with like: the same network, a similar period.
3. Say what the numbers are and where they stop. A network that gives no number for something has no number. Do not fill the gap with an estimate.
4. Link clicks are counted by Shager's own tracked links, per account. That shows which account sent the traffic.
5. End with what to do next: which posts to repeat, which hours to use (`get_best_times`).

To hear about results without polling, `create_webhook`: Shager sends signed events when a post is published or fails.

More: https://shager.ai/agents/quickstart.md
