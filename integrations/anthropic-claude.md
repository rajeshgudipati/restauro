# Anthropic Claude API — Integration Setup

## What this does for Restauro
Powers all AI agents in the platform: menu validation, BOM extraction, price shopping, reorder
recommendations, recipe suggestions, NPS sentiment analysis, weekly digest generation, and
natural-language query over restaurant data. Prompt caching keeps costs manageable for repeated
system prompts and large context windows.

## First needed in
Build 1 — Foundation (at least a stub; meaningful agent work starts Build 3–4)

## Lead time to get access
Immediate — sign up at console.anthropic.com, add a credit card, and API keys are available
within minutes. Enterprise agreements (for volume discounts) take 2–4 weeks to negotiate.

## Estimated cost
Pay-per-use. Approximate rates (check console.anthropic.com/pricing for current):
- claude-opus-4: ~$15 / 1M input tokens, ~$75 / 1M output tokens
- claude-sonnet-4: ~$3 / 1M input tokens, ~$15 / 1M output tokens
- claude-haiku-4: ~$0.25 / 1M input tokens, ~$1.25 / 1M output tokens
- Prompt cache writes: ~10% surcharge; cache reads: ~90% discount vs. base input price
- Budget $50–200/month per restaurant location depending on agent usage volume

## Setup steps
1. Go to https://console.anthropic.com and create an account (or sign in with Google).
2. Add a payment method under Billing.
3. Navigate to API Keys → Create Key. Name it `restauro-production` (or `restauro-dev`).
4. Copy the key immediately — it is only shown once.
5. Set usage limits under Billing → Usage Limits to avoid runaway costs during development.
6. For production: consider creating separate keys per environment (dev / staging / prod).
7. To use prompt caching, structure requests so the cacheable prefix (system prompt + large
   context) appears before the dynamic user turn. Use `cache_control: {type: "ephemeral"}` on
   the content blocks you want cached. Cache TTL is 5 minutes (default).

## Credentials needed
| Variable | Description |
|----------|-------------|
| `ANTHROPIC_API_KEY` | Secret API key from console.anthropic.com/api-keys |
| `ANTHROPIC_DEFAULT_MODEL` | Default model ID, e.g. `claude-sonnet-4-5` |
| `ANTHROPIC_OPUS_MODEL` | Model ID for complex reasoning tasks, e.g. `claude-opus-4-5` |
| `ANTHROPIC_HAIKU_MODEL` | Model ID for nightly batch jobs, e.g. `claude-haiku-4-5` |

## .env additions
```
ANTHROPIC_API_KEY=sk-ant-api03-...
ANTHROPIC_DEFAULT_MODEL=claude-sonnet-4-5
ANTHROPIC_OPUS_MODEL=claude-opus-4-5
ANTHROPIC_HAIKU_MODEL=claude-haiku-4-5
```

## Gotchas / known issues
- Model IDs change with each release. Pin exact model IDs (e.g. `claude-sonnet-4-5`) in config
  rather than aliases like `claude-sonnet-latest` to avoid silent behavior changes on deploys.
- Prompt cache TTL is 5 minutes. Long-running batch jobs that pause between chunks will miss
  cache. Structure nightly jobs to stream all requests within the TTL window.
- The Python SDK (`anthropic` package) and the Messages API are the right interface; avoid
  wrapping in LangChain unless you already depend on it — the abstraction leaks with caching.
- Rate limits are per-key, not per-account. If you hit limits, create separate keys per agent
  workload and request limit increases via the console.
- Output token limits vary by model. claude-opus-4 supports 32K output; haiku is lower.
  Long recipe or digest generation can hit limits — chunk accordingly.
- Streaming responses are required for user-facing agents (menu query UI) to avoid timeouts.
- Tool use (function calling) tokens count toward input token costs on each turn.

## Alternatives considered
OpenAI GPT-4o — considered but Claude's longer context window and stronger instruction-following
for structured data extraction (BOM, invoices) made it the better fit. Prompt caching economics
also favor Anthropic for Restauro's repeated-system-prompt pattern.

## Docs
https://docs.anthropic.com/en/api/getting-started
https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching
https://docs.anthropic.com/en/docs/about-claude/models
