#!/usr/bin/env python3
"""Market price rules for the console. USD per 1M tokens; estimates, not billing."""
import json
import os
import re
from pathlib import Path

STATE = Path(os.environ.get('CONTEXT_GATE_STATE', '~/.local/state/context-gate')).expanduser()
CONFIG_NAME = 'prices.json'
ROUTER_FREE_PRICE = {'match':'local-model-router-free','input':0.0,'output':0.0,'cache_read':0.0,'cache_write':0.0}
_EFFORT_SUFFIX_RE = re.compile(r'(?:-(?:thinking|low|mid|medium|high|xhigh|max))+$')
_DISPLAY_LABEL_RE = re.compile(r'^\s*([A-Za-z][A-Za-z0-9 .-]*?[A-Za-z0-9])\s*\(\s*(thinking|low|mid|medium|high|xhigh|max)\s*\)\s*$', re.I)
_SPEED_SUFFIX_RE = re.compile(r'^(.+?)-(?:thinking|low|mid|medium|high|xhigh|max)(?:-(?:thinking|low|mid|medium|high|xhigh|max))*-(fast|priority|lightning)$')


def display_label_identity(model):
    """'Gemini 4 Neon (High)' -> ('gemini-4-neon', 'high'); None when not a display label."""
    m = _DISPLAY_LABEL_RE.match(str(model or ''))
    if not m: return None
    slug = re.sub(r'\s+', '-', m.group(1).strip().lower())
    if slug.startswith('claude-'): slug = slug.replace('.', '-')
    return slug, m.group(2).lower()


# Cost display modes (console toggle, persisted in MODE_NAME):
#  - 'actual':   what the owner pays today; free tiers, free keys, local
#                deploys and every Local Model Router request count as $0.
#                When no owner rule matches, a verified list price is used
#                so a known model is not left unpriced.
#  - 'official': every request valued at the model's official public list
#                price, including requests that were free in practice. $0
#                "free to me" rules are ignored (unless tagged official_free,
#                i.e. the vendor itself lists the price as $0); models with no
#                official price stay unpriced (tokens only), never $0.
MODE_ACTUAL = 'actual'
MODE_OFFICIAL = 'official'
MODES = (MODE_ACTUAL, MODE_OFFICIAL)
MODE_NAME = 'cost-mode.json'

# Public list prices per 1M tokens (USD). Rules match by case-insensitive
# substring (covers prefixes like 'claude-sonnet' and suffixes like ':free'),
# first hit wins. Unknown models stay unpriced and are excluded from
# money sums instead of getting a guessed price.
# cache_write applies to tokens the provider bills at cache-creation rates
# (Anthropic reports them; defaults to 1.25x input when omitted).
DEFAULT_RULES = [
    # Official model pages checked 2026-10-31. Standard text rates, USD/1M.
    {'match': 'gpt-6.1-terra', 'input': 1, 'output': 5, 'cache_read': 0.05, 'cache_write': 1.25,
     'long_context_threshold': 272000, 'long_input_multiplier': 2, 'long_output_multiplier': 1.5,
     'source': 'https://developers.openai.com/api/docs/models/gpt-6.1-terra', 'verified_at': '2026-10-31'},
    {'match': 'gpt-6-1-terra', 'input': 1, 'output': 5, 'cache_read': 0.05, 'cache_write': 1.25,
     'long_context_threshold': 272000, 'long_input_multiplier': 2, 'long_output_multiplier': 1.5,
     'source': 'https://developers.openai.com/api/docs/models/gpt-6.1-terra', 'verified_at': '2026-10-31'},
    # GPT-5.6 Terra standard rates, USD/1M. Above 272k tokens input and cache
    # double and output rises 1.5x, same shape as GPT-6.1 Terra.
    {'match': 'gpt-5.6-terra',
     'model_ids': ['gpt-5.6-terra', 'gpt-5-6-terra'],
     'input': 2, 'output': 12, 'cache_read': 0.2, 'cache_write': 2.5,
     'long_context_threshold': 272000, 'long_input_multiplier': 2, 'long_output_multiplier': 1.5,
     'source': 'https://developers.openai.com/api/docs/pricing', 'verified_at': '2026-11-08'},
    {'match': 'gemini-3.8-flash', 'input': 0.75, 'output': 3.75, 'cache_read': 0.075, 'cache_write': 0.75,
     'exact_model': True,
     'effective_until': '2026-12-31', 'next_input': 1.5, 'next_output': 7.5, 'next_cache_read': 0.15,
     'source': 'https://ai.google.dev/gemini-api/docs/pricing#gemini-3.8-flash', 'verified_at': '2026-10-31'},
    # Gemini 4 Argon (Google official pricing page, checked 2026-11-03):
    # $2/$10, implicit-cache read $0.10 through 2026-11-30; doubles to
    # $4/$20, cache read $0.20 from 2026-12-01. Antigravity '-tiered'/'-trial'
    # route variants reuse the base model's verified official rates; they are
    # routing aliases, not newly priced tiers.
    {'match': 'gemini-4-argon', 'input': 2, 'output': 10, 'cache_read': 0.1, 'cache_write': 2,
     # Antigravity's own model list names 'gemini-pro-orchestrator-g1-pro'
     # "Orchestrator (Argon)", so it bills as Argon.
     # The same table names 'gemini-pro-orchestrator-argon' "Orchestrator (Argon)".
     'model_ids': ['gemini-4-argon', 'gemini-argon', 'gemini-pro-orchestrator-g1-pro', 'gemini-pro-orchestrator-argon', 'gemini-4-argon-tiered', 'gemini-4-argon-trial'],
     'effective_until': '2026-11-30', 'next_input': 4, 'next_output': 20, 'next_cache_read': 0.2,
     'source': 'https://ai.google.dev/gemini-api/docs/pricing#gemini-4-argon', 'verified_at': '2026-11-03'},
    # Gemini 4 Carbon (Google official pricing page, checked 2026-11-17):
    # $2/$10, implicit-cache read $0.10 through 2026-11-30; doubles to
    # $4/$20, cache read $0.20 from 2026-12-01. Flat across context lengths;
    # implicit caching only, so cache_write = input.
    {'match': 'gemini-4-carbon', 'input': 2, 'output': 10, 'cache_read': 0.1, 'cache_write': 2,
     # Antigravity's model table names 'gemini-pro-orchestrator' "Orchestrator (Carbon)".
     'model_ids': ['gemini-4-carbon', 'gemini-carbon', 'gemini-pro-orchestrator', 'gemini-4-carbon-tiered', 'gemini-4-carbon-trial'],
     'effective_until': '2026-11-30', 'next_input': 4, 'next_output': 20, 'next_cache_read': 0.2, 'next_cache_write': 4,
     'source': 'https://ai.google.dev/gemini-api/docs/pricing#gemini-4-carbon',
     'source_name': 'Google', 'price_basis': 'vendor', 'verified_at': '2026-11-17'},
    # Gemini 4 Hydrogen (Google official pricing page, checked 2026-11-15):
    # flat $1.50/$7.50, implicit-cache read $0.075; no long-context tier and
    # no dated price change. Implicit caching only, so cache_write = input.
    {'match': 'gemini-4-hydrogen', 'input': 1.5, 'output': 7.5, 'cache_read': 0.075, 'cache_write': 1.5,
     # Owner confirmed 2026-11-15: Antigravity's 'gemini-flash-worker-agy'
     # runs on Hydrogen, so it bills as Hydrogen.
     'model_ids': ['gemini-4-hydrogen', 'gemini-hydrogen', 'gemini-flash-worker-agy', 'gemini-4-hydrogen-tiered', 'gemini-4-hydrogen-trial'],
     'source': 'https://aistudio.google.com/docs/pricing#gemini-4-hydrogen', 'verified_at': '2026-11-15'},
    # Gemini 4 Neon (Google official pricing page, checked 2026-11-18):
    # flat $3/$15, implicit-cache read $0.15; no long-context tier and no
    # dated price change. Implicit caching only, so cache_write = input.
    {'match': 'gemini-4-neon', 'input': 3, 'output': 15, 'cache_read': 0.15, 'cache_write': 3,
     # Antigravity's model table names 'gemini-pro-orchestrator-neon' "Orchestrator (Neon)".
     'model_ids': ['gemini-4-neon', 'gemini-neon', 'gemini-pro-orchestrator-neon', 'gemini-4-neon-tiered', 'gemini-4-neon-trial'],
     'source': 'https://ai.google.dev/gemini-api/docs/pricing#gemini-4-neon',
     'source_name': 'Google', 'price_basis': 'vendor', 'verified_at': '2026-11-18'},
    # GPT-6.2 Astra standard rates (OpenAI official pricing page, checked 2026-11-17):
    # $8/$40, cached input $0.40, cache write $10 up to 272k input tokens;
    # above 272k input and cache double and output rises 1.5x.
    {'match': 'gpt-6.2-astra',
     'model_ids': ['gpt-6.2-astra', 'gpt-6-2-astra'],
     'input': 8, 'output': 40, 'cache_read': 0.4, 'cache_write': 10,
     'long_context_threshold': 272000, 'long_input_multiplier': 2, 'long_output_multiplier': 1.5,
     'source': 'https://developers.openai.com/api/docs/pricing',
     'source_name': 'OpenAI', 'price_basis': 'vendor', 'verified_at': '2026-11-17'},
    # GPT-6.2 Sol standard rates (OpenAI official pricing page, checked 2026-11-18):
    # $2/$10, cached input $0.10, cache write $2.50 up to 272k input tokens;
    # above 272k input and cache double and output rises 1.5x.
    {'match': 'gpt-6.2-sol',
     'model_ids': ['gpt-6.2-sol', 'gpt-6-2-sol'],
     'input': 2, 'output': 10, 'cache_read': 0.1, 'cache_write': 2.5,
     'long_context_threshold': 272000, 'long_input_multiplier': 2, 'long_output_multiplier': 1.5,
     'source': 'https://developers.openai.com/api/docs/pricing',
     'source_name': 'OpenAI', 'price_basis': 'vendor', 'verified_at': '2026-11-18'},
    # Verified 2026-10-08 against the OpenAI pricing table (standard tier).
    # gpt-6-astra is the top tier; batch/fast/ultrafast tiers are not modeled.
    {'match': 'gpt-6-astra', 'input': 10, 'output': 50, 'cache_read': 1, 'cache_write': 12.5},
    {'match': 'gpt-6.1-sol', 'input': 2, 'output': 10, 'cache_read': 0.1, 'cache_write': 2.5},
    {'match': 'gpt-6-1-sol', 'input': 2, 'output': 10, 'cache_read': 0.1, 'cache_write': 2.5},
    {'match': 'gpt-6-sol', 'input': 2, 'output': 10, 'cache_read': 0.2, 'cache_write': 2.5},
    # Verified 2026-10-02 against OpenAI's pricing docs and third-party trackers.
    {'match': 'gpt-6-luna', 'input': 0.1, 'output': 0.5, 'cache_read': 0.01, 'cache_write': 0.125},
    {'match': 'gpt-5.5', 'input': 5, 'output': 30, 'cache_read': 0.5},
    # Auto review became a free local feature: the Codex pricing page lists it
    # under "Local features" and the official 28-days-of-shipping X posts say
    # reviews are free (owner confirmed 2026-10-08). The old rule billed it at
    # GPT-5.6 Luna rates per the Codex changelog (2026-07-31).
    {'match': 'codex-auto-review', 'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0, 'official_free': True},
    # Claude Fable 5.2 (Anthropic official pricing page, checked 2026-11-19):
    # $8/$40, cache read $0.20, 5m cache write $10 (1.25x input) across 1M context.
    # Optional Fast Mode doubles rates ($16/$80). Precedes generic 'claude-fable-5'.
    {'match': 'claude-fable-5-2-fast',
     'model_ids': ['claude-fable-5-2-fast', 'claude-fable-5.2-fast'],
     'input': 16, 'output': 80, 'cache_read': 0.4, 'cache_write': 20,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-19'},
    {'match': 'claude-fable-5-2',
     'input': 8, 'output': 40, 'cache_read': 0.2, 'cache_write': 10,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-19'},
    {'match': 'claude-fable-5.2',
     'input': 8, 'output': 40, 'cache_read': 0.2, 'cache_write': 10,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-19'},
    # Claude Opus 5.5 Fast Mode (Anthropic official pricing, checked 2026-12-03):
    # doubles standard rates ($8/$40, cache read $0.40, 5m cache write $10).
    # Precedes substring rule 'claude-opus-5-5'.
    {'match': 'claude-opus-5-5-fast',
     'model_ids': ['claude-opus-5-5-fast', 'claude-opus-5.5-fast'],
     'input': 8, 'output': 40, 'cache_read': 0.4, 'cache_write': 10,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-12-03'},
    {'match': 'claude-opus-5-5', 'input': 4, 'output': 20, 'cache_read': 0.2},
    {'match': 'claude-opus-5.5', 'input': 4, 'output': 20, 'cache_read': 0.2},
    {'match': 'claude-opus-5', 'input': 5, 'output': 25, 'cache_read': 0.5},
    {'match': 'claude-opus-4', 'input': 15, 'output': 75, 'cache_read': 1.5},
    {'match': 'claude-sonnet-5-5', 'input': 2, 'output': 10, 'cache_read': 0.2},
    {'match': 'claude-sonnet-5.5', 'input': 2, 'output': 10, 'cache_read': 0.2},
    {'match': 'claude-sonnet-5', 'input': 2, 'output': 10, 'cache_read': 0.2},
    {'match': 'claude-sonnet-4', 'input': 3, 'output': 15, 'cache_read': 0.3},
    {'match': 'claude-3-7-sonnet', 'input': 3, 'output': 15, 'cache_read': 0.3},
    {'match': 'claude-3-5-sonnet', 'input': 3, 'output': 15, 'cache_read': 0.3},
    # Verified 2026-10-08 against the claude-api pricing table: prompts up to
    # 100K tokens. Longer prompts bill $0.50/$2.50 and are not modeled here.
    {'match': 'claude-haiku-5-5', 'input': 0.1, 'output': 0.5, 'cache_read': 0.01, 'cache_write': 0.125},
    {'match': 'claude-haiku-5.5', 'input': 0.1, 'output': 0.5, 'cache_read': 0.01, 'cache_write': 0.125},
    {'match': 'claude-haiku-4', 'input': 1, 'output': 5, 'cache_read': 0.1},
    # Grok 4.7 list price (xAI / Bedrock global): $2 / $6, cache read $0.50.
    # Same numbers as the official rule, so 按付费设置 can price a named Grok call.
    {'match': 'grok-4.7', 'input': 2, 'output': 6, 'cache_read': 0.5, 'cache_write': 2.5},
    # Cursor's model slug "default" is the catalog entry Auto. This session was
    # told to continue on a Grok model; Auto has no separate token rate, so it
    # uses the verified Grok 4.7 list price above. Exact ids only.
    {'match': 'cursor-auto',
     'model_ids': ['auto', 'cursor-auto', 'default'],
     'input': 2, 'output': 6, 'cache_read': 0.5, 'cache_write': 2.5},
    {'match': 'claude-3-5-haiku', 'input': 0.8, 'output': 4, 'cache_read': 0.08},
    {'match': 'glm-5.3-flash', 'input': 0.15, 'output': 0.5, 'cache_read': 0.03},
    {'match': 'glm-5-3-flash', 'input': 0.15, 'output': 0.5, 'cache_read': 0.03},
    {'match': 'glm-5.3', 'input': 1.4, 'output': 4.4, 'cache_read': 0.26},
    {'match': 'glm-5-3', 'input': 1.4, 'output': 4.4, 'cache_read': 0.26},
    {'match': 'glm-', 'input': 0.6, 'output': 2.2, 'cache_read': 0.11},
    # Free per owner confirmation 2026-10-08: DeepSeek-V4-Flash, qwen3-14b (local).
    {'match': 'deepseek-v4-flash', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': 'qwen3-14b', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': 'nemotron-3', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': 'qwen2.5-coder', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': 'kimi-k3', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': 'openrouter/free', 'input': 0, 'output': 0, 'cache_read': 0},
    {'match': ':free', 'input': 0, 'output': 0, 'cache_read': 0},
]

# Official-price references include vendor list prices and clearly labelled
# hosting-provider list prices for open models. These are estimates of the
# same usage at a public rate, never evidence of what the owner actually paid.
# New references were fetched 2026-10-31; no automatic price-fetch job is used.
# Ambiguous aliases, web-only models and models lacking verifiable per-token
# prices stay unpriced. Do not substitute a nearby model or another size.
OFFICIAL_RULES = [
    # Exact, explicitly verified model identities; provider prefixes and :free
    # do not change the model used for a public-price comparison.
    {'match': 'muse-wonder-1.0',
     'model_ids': ['muse-wonder-1.0', 'muse-wonder'],
     'input': 4,
     'output': 20,
     'cache_read': 0.2,
     'cache_write': 4,
     'source': 'https://dev.meta.ai/docs/pricing-rate-limits',
     'source_name': 'Meta',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31'},
    {'match': 'muse-spark-1.3-contributor',
     'model_ids': ['muse-spark-1.3-contributor', 'muse-spark-1.2-contributor'],
     'input': 0.1,
     'output': 0.2,
     'cache_read': 0.002,
     'cache_write': 0.1,
     'source': 'https://dev.meta.ai/docs/pricing-rate-limits',
     'source_name': 'Meta',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31',
     'price_note': 'contributor'},
    # Muse app usage export carries no model name (owner choice 2026-11-25):
    # bill it at Muse Spark 1.3 Standard list price.
    {'match': 'muse',
     'model_ids': ['muse'],
     'input': 1.25,
     'output': 4.25,
     'cache_read': 0.15,
     'cache_write': 1.25,
     'source': 'https://dev.meta.ai/docs/pricing-rate-limits',
     'source_name': 'Meta',
     'price_basis': 'vendor',
     'verified_at': '2026-11-25',
     'price_note': 'Muse app, priced as muse-spark-1.3; cache reads estimated at the ledger-wide hit rate',
     'estimate_cache': True},
    {'match': 'muse-spark-1.3',
     'model_ids': ['muse-spark-1.3', 'muse-spark-1.2', 'muse-spark-1.1'],
     'input': 1.25,
     'output': 4.25,
     'cache_read': 0.15,
     'cache_write': 1.25,
     'source': 'https://dev.meta.ai/docs/pricing-rate-limits',
     'source_name': 'Meta',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31'},
    {'match': 'deepseek-v4.1-flash',
     'model_ids': ['deepseek-v4.1-flash',
                   'deepseek-v4.1-flash-1017',
                   'deepseek-v4-flash',
                   'deepseek-v4-flash-vision-exp',
                   'deepseek-flash'],
     'input': 0.3,
     'output': 1.2,
     'cache_read': 0.006,
     'cache_write': 0.3,
     'source': 'https://api-docs.deepseek.com/quick_start/pricing/',
     'source_name': 'DeepSeek',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31',
     'price_note': 'peak_reference'},
    {'match': 'mercury-3',
     'model_ids': ['mercury-3'],
     'input': 0.2,
     'output': 0.7,
     'cache_read': 0.02,
     'cache_write': 0.2,
     'source': 'https://www.inceptionlabs.ai/blog/introducing-mercury-3',
     'source_name': 'Inception',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31',
     'price_note': 'standard_list'},
    {'match': 'qwen3.8-27b',
     'model_ids': ['qwen3.8-27b'],
     'input': 0.5,
     'output': 3,
     'cache_read': 0.1,
     'cache_write': 0.625,
     'source': 'https://www.qwencloud.com/models/qwen3.8-27b',
     'source_name': 'QwenCloud',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31',
     'price_note': 'implicit_cache'},
    {'match': 'qwen3.8-flash-next',
     'model_ids': ['qwen3.8-flash-next', 'qwen3.8-flash'],
     'input': 0.15,
     'output': 0.47,
     'cache_read': 0.016,
     'cache_write': 0.2,
     'source': 'https://www.qwencloud.com/models/qwen3.8-flash',
     'source_name': 'QwenCloud',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31',
     'price_note': 'qwen_flash_reference'},
    {'match': 'mimo-v2.6-flash',
     'model_ids': ['mimo-v2.6-flash'],
     'input': 0.14,
     'output': 0.28,
     'cache_read': 0.0028,
     'cache_write': 0.14,
     'source': 'https://openrouter.ai/api/v1/models/xiaomi/mimo-v2.6-flash/endpoints',
     'source_name': 'Xiaomi via OpenRouter',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31'},
    {'match': 'step-5-preview',
     'model_ids': ['step-5-preview'],
     'input': 1,
     'output': 2.7,
     'cache_read': 0.1,
     'cache_write': 1,
     'source': 'https://openrouter.ai/api/v1/models/stepfun/step-5-preview/endpoints',
     'source_name': 'StepFun via OpenRouter',
     'price_basis': 'vendor',
     'verified_at': '2026-10-31'},
    {'match': 'nemotron-3-ultra-550b-a55b',
     'model_ids': ['nemotron-3-ultra-550b-a55b'],
     'input': 0.5,
     'output': 2.2,
     'cache_read': 0.1,
     'cache_write': 0.5,
     'source': 'https://openrouter.ai/api/v1/models/nvidia/nemotron-3-ultra-550b-a55b/endpoints',
     'source_name': 'DeepInfra via OpenRouter',
     'price_basis': 'provider',
     'verified_at': '2026-10-31'},
    {'match': 'nemotron-3-super-120b-a12b',
     'model_ids': ['nemotron-3-super-120b-a12b'],
     'input': 0.3,
     'output': 2.4,
     'cache_read': 0.15,
     'cache_write': 0.3,
     'source': 'https://openrouter.ai/api/v1/models/nvidia/nemotron-3-super-120b-a12b/endpoints',
     'source_name': 'Crusoe via OpenRouter',
     'price_basis': 'provider',
     'verified_at': '2026-10-31'},
    {'match': 'muse-glimmer-30b',
     'model_ids': ['muse-glimmer-30b'],
     'input': 0.3,
     'output': 1.2,
     'cache_read': 0.04,
     'cache_write': 0.3,
     'source': 'https://openrouter.ai/api/v1/models/meta/muse-glimmer-30b/endpoints',
     'source_name': 'DeepInfra via OpenRouter',
     'price_basis': 'provider',
     'verified_at': '2026-10-31'},
    {'match': 'qwen3-14b',
     'model_ids': ['qwen3-14b'],
     'input': 0.12,
     'output': 0.24,
     'cache_read': 0.12,
     'cache_write': 0.12,
     'source': 'https://openrouter.ai/api/v1/models/qwen/qwen3-14b/endpoints',
     'source_name': 'OpenRouter',
     'price_basis': 'provider',
     'verified_at': '2026-10-31',
     'price_note': 'no_cache_discount'},

    # Claude Fable 5.1 / 5: $10 in, $50 out, cache read $0.25 (Anthropic
    # model table, claude-api reference cached 2026-10-06; Bedrock global
    # identical, 5m cache write $12.50).
    {'match': 'claude-fable-5', 'input': 10, 'output': 50, 'cache_read': 0.25, 'cache_write': 12.5},
    # Kimi K3 (Bedrock global): $3 / $15, cache read $0.30, cache write $3.75.
    {'match': 'kimi-k3', 'input': 3, 'output': 15, 'cache_read': 0.3, 'cache_write': 3.75},
    # Grok 4.7 (Bedrock global): $2 / $6, cache read $0.50.
    {'match': 'grok-4.7', 'input': 2, 'output': 6, 'cache_read': 0.5, 'cache_write': 2.5},
    # Amazon Nova Micro (Bedrock in-region; first-party AWS model).
    {'match': 'nova-micro', 'input': 0.035, 'output': 0.14, 'cache_read': 0.00875, 'cache_write': 0.035},
    # gpt-oss-20b (Bedrock in-region; open-weight, no OpenAI API price).
    {'match': 'gpt-oss-20b', 'input': 0.07, 'output': 0.3},
    # gpt-oss-120b (open-weight, no OpenAI API price; hosting-provider list
    # price via OpenRouter endpoints, checked 2026-11-03: Amazon Bedrock /
    # Together / Groq all list $0.15 in, $0.60 out per 1M; cache read $0.075
    # where offered). The measured medium-effort id is the only ledger name.
    {'match': 'gpt-oss-120b',
     'model_ids': ['gpt-oss-120b', 'gpt-oss-120b-medium'],
     'input': 0.15,
     'output': 0.6,
     'cache_read': 0.075,
     'cache_write': 0.15,
     'source': 'https://openrouter.ai/api/v1/models/openai/gpt-oss-120b/endpoints',
     'source_name': 'Amazon Bedrock / Together via OpenRouter',
     'price_basis': 'provider',
     'verified_at': '2026-11-03'},
    {'match': 'minimax-m3',
     'model_ids': ['minimax-m3'],
     'input': 0.3,
     'output': 1.2,
     'cache_read': 0.06,
     'cache_write': 0.3,
     'long_context_threshold': 512000,
     'long_input_multiplier': 2,
     'long_output_multiplier': 2,
     'source': 'https://platform.minimax.io/docs/guides/pricing-paygo',
     'source_name': 'MiniMax',
     'price_basis': 'vendor',
     'verified_at': '2026-11-17'},
    # DeepSeek V3.2 (Bedrock in-region).
    {'match': 'deepseek.v3.2', 'input': 0.62, 'output': 1.85},
    {'match': 'deepseek-v3.2', 'input': 0.62, 'output': 1.85},
    # AWS Quick desktop pool models (quick-shim -> us.anthropic.claude-*-5-5):
    # priced at Anthropic official list rates in official-price mode; $0 in actual mode.
    {'match': 'quick/opus-5.5',
     'model_ids': ['quick/opus-5.5', 'quick/smart'],
     'input': 4, 'output': 20, 'cache_read': 0.2, 'cache_write': 5,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-22'},
    {'match': 'quick/sonnet-5.5',
     'model_ids': ['quick/sonnet-5.5', 'quick/balanced'],
     'input': 2, 'output': 10, 'cache_read': 0.2, 'cache_write': 2.5,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-22'},
    {'match': 'quick/haiku-5.5',
     'model_ids': ['quick/haiku-5.5', 'quick/fast'],
     'input': 0.1, 'output': 0.5, 'cache_read': 0.01, 'cache_write': 0.125,
     'source': 'https://www.anthropic.com/pricing',
     'source_name': 'Anthropic', 'price_basis': 'vendor', 'verified_at': '2026-11-22'},
    # Cognition SWE official prices (docs.devin.ai/desktop/models, listed as of
    # 2026-11-09, verified 2026-12-03). 官方未列缓存写价，按 input 计。
    # Self-serve Desktop/CLI usage is free before 2026-12-08 as a plan benefit;
    # that subscription discount is not modelled.
    # SWE-2.1 Ultrafast is $5/$25, cache read $0.50, with no dated price change.
    {'match': 'swe-2-1-lightning',
     'model_ids': ['swe-2-1-lightning', 'swe-2.1-lightning'],
     'input': 5, 'output': 25, 'cache_read': 0.5, 'cache_write': 5,
     'source': 'https://docs.devin.ai/desktop/models',
     'source_name': 'Cognition', 'price_basis': 'vendor', 'verified_at': '2026-12-03',
     'price_note': 'SWE-2.1 Ultrafast'},
    # SWE-2.1 is $0.50/$2.50, cache read $0.05 through 2027-01-30 Pacific;
    # afterwards the official list price is $2/$10, cache read $0.20.
    {'match': 'swe-2-1',
     'model_ids': ['swe-2-1', 'swe-2.1'],
     'input': 0.5, 'output': 2.5, 'cache_read': 0.05, 'cache_write': 0.5,
     'effective_until': '2027-01-30',
     'next_input': 2, 'next_output': 10, 'next_cache_read': 0.2, 'next_cache_write': 2,
     'source': 'https://docs.devin.ai/desktop/models',
     'source_name': 'Cognition', 'price_basis': 'vendor', 'verified_at': '2026-12-03'},
    # SWE-2 is $0.50/$2.50, cache read $0.05 through 2026-12-31 Pacific;
    # afterwards the official list price is $3/$15, cache read $0.30.
    {'match': 'swe-2',
     'model_ids': ['swe-2', 'swe-2-lightning'],
     'input': 0.5, 'output': 2.5, 'cache_read': 0.05, 'cache_write': 0.5,
     'effective_until': '2026-12-31',
     'next_input': 3, 'next_output': 15, 'next_cache_read': 0.3, 'next_cache_write': 3,
     'source': 'https://docs.devin.ai/desktop/models',
     'source_name': 'Cognition', 'price_basis': 'vendor', 'verified_at': '2026-12-03',
     'price_note': 'swe-2-lightning is a speed tier without its own official price; priced as SWE-2'},
    # Tencent Cloud TokenHub official list (Singapore region, updated 2026-12-02):
    # Hy3 (API parameter hy3, Hunyuan 3) is $0.132/$0.528, cache read $0.033.
    {'match': 'hunyuan3',
     'model_ids': ['hunyuan3', 'hunyuan-3', 'hy3', 'hunyuan-hy3'],
     'input': 0.132, 'output': 0.528, 'cache_read': 0.033, 'cache_write': 0.132,
     'source': 'https://www.tencentcloud.com/document/product/1300/78937',
     'source_name': 'Tencent Cloud', 'price_basis': 'vendor', 'verified_at': '2026-12-03',
     'price_note': 'Hy3, Singapore list'},
    # Meituan LongCat 2.5 official limited-time discounted pay-as-you-go price:
    # $0.30/$1.20, cache read $0.006; the standard price is published only in CNY.
    {'match': 'longcat-2.5',
     'model_ids': ['longcat-2.5'],
     'input': 0.3, 'output': 1.2, 'cache_read': 0.006, 'cache_write': 0.3,
     'source': 'https://longcat.com/platform/docs/pricing/longcat-2.5',
     'source_name': 'Meituan LongCat', 'price_basis': 'vendor', 'verified_at': '2026-12-03',
     'price_note': 'limited-time discounted pay-as-you-go'},
]


def config_path(state_dir=STATE):
    return Path(state_dir) / CONFIG_NAME


def _user_document(state_dir):
    path = config_path(state_dir)
    if path.is_file():
        try:
            document = json.loads(path.read_text())
            return document if isinstance(document, dict) else {}
        except (OSError, ValueError):
            pass
    return {}


def _user_list(document, key):
    value = document.get(key)
    return [rule for rule in value if isinstance(rule, dict) and isinstance(rule.get('match'), str)] if isinstance(value, list) else []


def _validated(rules):
    valid = []
    def rate(value):
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and 0 <= value < float('inf'))
    for rule in rules:
        identities=rule.get('model_ids')
        if identities is not None:
            if not isinstance(identities,list) or not identities or any(not isinstance(name,str) or not name.strip() for name in identities):continue
            rule['model_ids']=[name.lower().strip() for name in identities]
        # A malformed override must not label an unknown model as free, nor
        # poison the entire stats JSON with NaN/Infinity.
        if (not rule['match'].strip() or not all(rate(rule.get(key)) for key in ('input', 'output'))
                or any(key in rule and not rate(rule[key]) for key in ('cache_read', 'cache_write'))):
            continue
        rule.setdefault('cache_read', round(rule['input'] * 0.1, 6))
        rule.setdefault('cache_write', round(rule['input'] * 1.25, 6))
        if all(rate(rule[key]) for key in ('input', 'output', 'cache_read', 'cache_write')):
            valid.append(rule)
    return valid


def is_free(rule):
    return rule is not None and rule['input'] == 0 and rule['output'] == 0


def load_rules(state_dir=STATE, mode=MODE_ACTUAL):
    """Price rules for one cost mode; first substring hit wins.

    actual:   user rules, then DEFAULT_RULES (unchanged behaviour).
    official: user `official_rules`, then every non-free user/built-in rule,
              then OFFICIAL_RULES. $0 rules survive only when tagged
              official_free (the vendor's own list price is $0), so a model
              that is merely free to the owner falls through to its official
              price or stays unpriced.
    """
    document = _user_document(state_dir)
    user = _user_list(document, 'rules')
    if mode != MODE_OFFICIAL:
        # Owner rules and built-in payment rates win. Verified list prices fill
        # the rest, so Muse, Mercury, GPT-OSS and the other catalogued models
        # are not left unpriced. A $0 owner rule still stays $0.
        listed = [dict(rule) for rule in OFFICIAL_RULES if not is_free(rule) or rule.get('official_free') is True]
        return _validated([dict(rule) for rule in user + DEFAULT_RULES] + listed)
    official = _validated([dict(rule) for rule in _user_list(document, 'official_rules')])
    rest = _validated([dict(rule) for rule in user + DEFAULT_RULES + OFFICIAL_RULES])
    return official + [rule for rule in rest if not is_free(rule) or rule.get('official_free') is True]


def normalize_mode(value):
    return value if value in MODES else MODE_ACTUAL


def mode_path(state_dir=STATE):
    return Path(state_dir) / MODE_NAME


def load_mode(state_dir=STATE):
    """Persisted console cost mode; anything unreadable means 'actual'."""
    try:
        document = json.loads(mode_path(state_dir).read_text())
    except (OSError, ValueError):
        return MODE_ACTUAL
    return normalize_mode(document.get('mode') if isinstance(document, dict) else None)


def save_mode(state_dir, mode):
    if mode not in MODES:
        raise ValueError('unknown cost mode')
    path = mode_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_name(path.name + '.tmp')
    fd = os.open(temp, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, json.dumps({'mode': mode}).encode())
    finally:
        os.close(fd)
    os.replace(temp, path)
    return mode


def price_for(model, rules=None, state_dir=STATE, platform=None, mode=MODE_ACTUAL):
    # Backboard is a paid upstream even when reached through the local router.
    if platform == 'router' and mode != MODE_OFFICIAL and not str(model or '').lower().startswith('backboard/'):
        return ROUTER_FREE_PRICE
    if rules is None:
        rules = load_rules(state_dir, mode)
    label = display_label_identity(model)
    name = label[0] if label else str(model or '').lower()
    full_id = name[:-len(':free')] if name.endswith(':free') else name
    identity = full_id.rsplit('/', 1)[-1]
    base_full_id = _EFFORT_SUFFIX_RE.sub('', full_id)
    base_identity = _EFFORT_SUFFIX_RE.sub('', identity)
    speed_match = _SPEED_SUFFIX_RE.match(identity)
    speed_identity = speed_match.group(1) + '-' + speed_match.group(2) if speed_match else None
    speed_full_match = _SPEED_SUFFIX_RE.match(full_id)
    speed_full_id = speed_full_match.group(1) + '-' + speed_full_match.group(2) if speed_full_match else None
    if isinstance(rules, dict):
        return rules.get(name)
    for rule in rules:
        if rule.get('model_ids') is not None:
            ids = rule['model_ids']
            if (identity in ids or full_id in ids or base_identity in ids or base_full_id in ids
                    or (speed_identity is not None and speed_identity in ids)
                    or (speed_full_id is not None and speed_full_id in ids)):
                return rule
            continue
        if rule.get('exact_model'):
            if _EFFORT_SUFFIX_RE.sub('', name) != rule['match'].lower():
                continue
        if rule['match'].lower() in name:
            return rule
    return None


_CACHE_RATE = {}


def overall_cache_rate(state_dir=STATE, ttl=600):
    """Ledger-wide cache-read share of input, over rows that report cache data.
    Used only to estimate cache reads for sources that export none (Muse)."""
    import sqlite3, time
    key = str(state_dir)
    hit = _CACHE_RATE.get(key)
    if hit and time.monotonic() - hit[1] < ttl:
        return hit[0]
    rate = 0.0
    try:
        db = sqlite3.connect('file:' + str(Path(state_dir) / 'tokens.sqlite3') + '?mode=ro', uri=True, timeout=2)
        try:
            total, cached = db.execute(
                "SELECT SUM(actual_input), SUM(cached) FROM turns WHERE cached IS NOT NULL "
                "AND actual_input > 0 AND platform != 'muse'").fetchone()
        finally:
            db.close()
        if total: rate = max(0.0, min(1.0, (cached or 0) / total))
    except Exception:
        rate = hit[0] if hit else 0.0
    _CACHE_RATE[key] = (rate, time.monotonic())
    return rate


def row_cost_breakdown(model, input_tokens, output_tokens, cached_tokens, rules=None, state_dir=STATE, cache_creation=None, platform=None, rule=None, mode=MODE_ACTUAL, at=None):
    """Return `(actual_cost, no_cache_cost, cache_saved)` in USD, or None when unpriced.

    input_tokens counts every billed input token INCLUDING cache-read and
    cache-creation tokens (the ledger convention for every platform); those
    two subsets are re-priced at their own rates and removed from the
    plain-input bucket first. Callers that already resolved the rule may pass
    it as `rule` to skip the lookup.
    """
    if rule is None:
        rule = price_for(model, rules, state_dir, platform=platform, mode=mode)
    if rule is None:
        return None
    if (rule.get('effective_until') and at is not None) or (
            rule.get('long_context_threshold') and (input_tokens or 0) > rule['long_context_threshold']):
        rule = dict(rule)
        if rule.get('effective_until') and at is not None:
            import datetime
            try: day = datetime.datetime.fromtimestamp(float(at), datetime.timezone.utc).date().isoformat()
            except (ValueError, TypeError, OverflowError, OSError): day = None
            if day and day > rule['effective_until']:
                for name in ('input', 'output', 'cache_read', 'cache_write'):
                    if 'next_' + name in rule: rule[name] = rule['next_' + name]
        if rule.get('long_context_threshold') and (input_tokens or 0) > rule['long_context_threshold']:
            for name in ('input', 'cache_read', 'cache_write'): rule[name] *= rule.get('long_input_multiplier', 1)
            rule['output'] *= rule.get('long_output_multiplier', 1)
    total_input = input_tokens or 0
    total_output = output_tokens or 0
    if rule.get('estimate_cache') and not cached_tokens:
        cached_tokens = round(total_input * overall_cache_rate(state_dir))
    cached = min(cached_tokens or 0, total_input)
    creation = min(cache_creation or 0, total_input - cached)
    plain = total_input - cached - creation
    actual = round(plain / 1e6 * rule['input']
                   + creation / 1e6 * rule['cache_write']
                   + cached / 1e6 * rule['cache_read']
                   + total_output / 1e6 * rule['output'], 6)
    no_cache = round(total_input / 1e6 * rule['input'] + total_output / 1e6 * rule['output'], 6)
    return actual, no_cache, round(no_cache - actual, 6)


def row_cost(model, input_tokens, output_tokens, cached_tokens, rules=None, state_dir=STATE, cache_creation=None, platform=None, rule=None, mode=MODE_ACTUAL, at=None):
    """USD cost of one measured row, or None when the model has no price."""
    breakdown = row_cost_breakdown(
        model, input_tokens, output_tokens, cached_tokens, rules=rules, state_dir=state_dir,
        cache_creation=cache_creation, platform=platform, rule=rule, mode=mode, at=at)
    return None if breakdown is None else breakdown[0]


def ensure_config(state_dir=STATE):
    path = config_path(state_dir)
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = {'note': 'USD per 1M tokens. Rules match by lowercase substring, first hit wins; user rules run before built-ins. Unpriced models are excluded from money sums. cache_write defaults to 1.25x input when omitted. Optional "official_rules" (same shape) are used only by the console\'s official-price mode, before everything else; $0 rules are ignored in that mode.',
               'rules': DEFAULT_RULES}
    import os
    fd = os.open(path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, json.dumps(payload, ensure_ascii=False, indent=2).encode())
    finally:
        os.close(fd)
    return path
