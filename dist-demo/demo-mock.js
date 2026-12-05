/* Context Gate — 100% Static Browser Mock Engine (Zero Backend / Zero Private Data) */
(function () {
  'use strict';

  const DEMO_MODE_VERSION = '2026.12.demo';
  const WALLET_SEED = {"bootstrap":{"catalogVersion":"2026-10-31-r1","catalogUpdatedAt":"2026-10-31","models":[{"apiProvider":"Anthropic","cacheReadPrice":"0.25","cacheWritePrice":"12.50","category":["Text","Coding","Reasoning"],"contextWindow":"1000000","creator":"Anthropic","currency":"USD","displayName":"Claude Fable 5.1","family":null,"id":"anthropic/claude-fable-5-1","inputPrice":"10","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"claude-fable-5-1","officialDocsUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialModelUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"50","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.10","cacheWritePrice":"1.25","category":["Fast","Budget"],"contextWindow":null,"creator":"Anthropic","currency":"USD","displayName":"Claude Haiku 4.5","family":null,"id":"anthropic/claude-haiku-4-5","inputPrice":"1","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"claude-haiku-4-5","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"5","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.01","cacheWritePrice":"0.125","category":["Fast","Budget","Text"],"contextWindow":"1000000","creator":"Anthropic","currency":"USD","displayName":"Claude Haiku 5.5","family":null,"id":"anthropic/claude-haiku-5-5","inputPrice":"0.10","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"claude-haiku-5-5","officialDocsUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialModelUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"0.50","priceConditions":"按提示长度分档（计算时按提示长度自动选档）：≤100,000 tokens 为标准档；>100,000 tokens 为长上下文档（输入 $0.50、输出 $2.50、缓存读 $0.05、缓存写 $0.625 per 1M）。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.50","cacheWritePrice":"6.25","category":["Text","Coding","Reasoning"],"contextWindow":null,"creator":"Anthropic","currency":"USD","displayName":"Claude Opus 5","family":null,"id":"anthropic/claude-opus-5","inputPrice":"5","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"claude-opus-5","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"25","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.20","cacheWritePrice":"5","category":["Text","Coding","Reasoning"],"contextWindow":"1000000","creator":"Anthropic","currency":"USD","displayName":"Claude Opus 5.5","family":null,"id":"anthropic/claude-opus-5-5","inputPrice":"4","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"claude-opus-5-5","officialDocsUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialModelUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"20","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.30","cacheWritePrice":"3.75","category":["Text","Coding"],"contextWindow":null,"creator":"Anthropic","currency":"USD","displayName":"Claude Sonnet 4.6","family":null,"id":"anthropic/claude-sonnet-4-6","inputPrice":"3","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"claude-sonnet-4-6","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"15","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.20","cacheWritePrice":"2.50","category":["Text","Coding"],"contextWindow":null,"creator":"Anthropic","currency":"USD","displayName":"Claude Sonnet 5","family":null,"id":"anthropic/claude-sonnet-5","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"claude-sonnet-5","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"10","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Anthropic","cacheReadPrice":"0.10","cacheWritePrice":"2.50","category":["Text","Coding","Reasoning"],"contextWindow":"1000000","creator":"Anthropic","currency":"USD","displayName":"Claude Sonnet 5.5","family":null,"id":"anthropic/claude-sonnet-5-5","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"claude-sonnet-5-5","officialDocsUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialModelUrl":"https://platform.claude.com/docs/en/about-claude/models/overview","officialPricingUrl":"https://platform.claude.com/docs/en/about-claude/pricing","outputPrice":"10","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Cohere","cacheReadPrice":null,"cacheWritePrice":null,"category":["Text","Reasoning","Multimodal"],"contextWindow":"128000","creator":"Cohere","currency":"USD","displayName":"Command A+","id":"cohere/command-a-plus-05-2026","inputPrice":null,"isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":"64000","maxOutputTokens":"64000","name":"command-a-plus-05-2026","officialDocsUrl":"https://docs.cohere.com/docs/command-a-plus","officialModelUrl":"https://docs.cohere.com/docs/command-a-plus","officialPricingUrl":"https://docs.cohere.com/docs/command-a-plus","outputPrice":null,"priceConditions":"Official API evaluation is free until key rate limits; production deployment may require a Model Vault/sales contract. No universal production token tariff verified: prices and cache support remain null.","priceLastVerifiedAt":null,"pricingUnit":"MILLION_TOKENS","releaseDate":"2026-05-20","status":"CURRENT","supportsCache":null,"supportsReasoning":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"DeepSeek","cacheReadPrice":"0.044","cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":"1000000","creator":"DeepSeek","currency":"USD","displayName":"DeepSeek-V4-Pro-0813","family":null,"id":"deepseek/deepseek-v4-pro","inputPrice":"1.32","isBuiltIn":true,"isCustom":false,"maxOutput":"384000","maxOutputTokens":"384000","name":"deepseek-v4-pro","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://api-docs.deepseek.com/quick_start/pricing","outputPrice":"3.96","priceConditions":"非高峰时段半价：输入 $0.66 / 缓存 $0.022 / 输出 $1.98 per 1M。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"DeepSeek","cacheReadPrice":"0.006","cacheWritePrice":null,"category":["Fast","Budget","Text"],"contextWindow":"1000000","creator":"DeepSeek","currency":"USD","displayName":"DeepSeek-V4.1-Flash","family":null,"id":"deepseek/deepseek-flash","inputPrice":"0.3","isBuiltIn":true,"isCustom":false,"maxOutput":"384000","maxOutputTokens":"384000","name":"deepseek-flash","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://api-docs.deepseek.com/quick_start/pricing","outputPrice":"1.2","priceConditions":"非高峰时段（页面定义）半价：输入 $0.15 / 缓存 $0.003 / 输出 $0.6 per 1M。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.03","cacheWritePrice":null,"category":["Fast","Text","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 2.5 Flash","family":null,"id":"google/gemini-2.5-flash","inputPrice":"0.30","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-2.5-flash","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"2.50","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.01","cacheWritePrice":null,"category":["Budget","Fast","Text"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 2.5 Flash-Lite","family":null,"id":"google/gemini-2.5-flash-lite","inputPrice":"0.10","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-2.5-flash-lite","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"0.40","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.125","cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 2.5 Pro","family":null,"id":"google/gemini-2.5-pro","inputPrice":"1.25","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-2.5-pro","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"10","priceConditions":"提示 >200k tokens 档：输入 $2.50 / 缓存 $0.25 / 输出 $15 per 1M。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.05","cacheWritePrice":null,"category":["Fast","Text","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3 Flash Preview","family":null,"id":"google/gemini-3-flash-preview","inputPrice":"0.50","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3-flash-preview","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"3.00","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.025","cacheWritePrice":null,"category":["Budget","Fast","Text"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3.1 Flash-Lite","family":null,"id":"google/gemini-3.1-flash-lite","inputPrice":"0.25","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3.1-flash-lite","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"1.50","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.20","cacheWritePrice":null,"category":["Reasoning","Coding","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3.1 Pro Preview","family":null,"id":"google/gemini-3.1-pro-preview","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3.1-pro-preview","officialDocsUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.1-pro-preview","officialModelUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.1-pro-preview","officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"12","priceConditions":"提示 >200k tokens 档：输入 $4 / 缓存 $0.40 / 输出 $18 per 1M。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"PREVIEW","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.03","cacheWritePrice":null,"category":["Budget","Fast","Text"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3.5 Flash-Lite","family":null,"id":"google/gemini-3.5-flash-lite","inputPrice":"0.30","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3.5-flash-lite","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"2.50","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.075","cacheWritePrice":null,"category":["Fast","Text","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3.6 Flash","family":null,"id":"google/gemini-3.6-flash","inputPrice":"0.75","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3.6-flash","officialDocsUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.6-flash","officialModelUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.6-flash","officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"3.75","priceConditions":"2027-01-01 起价格翻倍。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.075","cacheWritePrice":null,"category":["Fast","Coding","Text","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 3.8 Flash","family":null,"id":"google/gemini-3.8-flash","inputPrice":"0.75","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-3.8-flash","officialDocsUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash","officialModelUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash","officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"3.75","priceConditions":"2027-01-01 起价格翻倍。","priceLastVerifiedAt":"2026-10-31","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-31","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Gemini API","cacheReadPrice":"0.10","cacheWritePrice":null,"category":["Reasoning","Coding","Text","Multimodal"],"contextWindow":"1048576","creator":"Google","currency":"USD","displayName":"Gemini 4 Argon","family":null,"id":"google/gemini-4-argon","inputPrice":"2.00","isBuiltIn":true,"isCustom":false,"maxOutput":"65536","maxOutputTokens":"65536","name":"gemini-4-argon","officialDocsUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-4-argon","officialModelUrl":"https://ai.google.dev/gemini-api/docs/models/gemini-4-argon","officialPricingUrl":"https://ai.google.dev/gemini-api/docs/pricing","outputPrice":"10","priceConditions":"2026-12-01 起价格翻倍（输入 $4 / 缓存 $0.20 / 输出 $20）。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":"0.26","cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"GLM-5.1","family":null,"id":"zai/glm-5.1","inputPrice":"1.4","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"GLM-5.1","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":"4.4","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":"0.26","cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"GLM-5.2","family":null,"id":"zai/glm-5.2","inputPrice":"1.4","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"GLM-5.2","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":"4.4","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":"0.26","cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"GLM-5.3","family":null,"id":"zai/glm-5.3","inputPrice":"1.4","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"GLM-5.3","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":"4.4","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":"0.03","cacheWritePrice":null,"category":["Fast","Budget","Text"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"GLM-5.3-Flash","family":null,"id":"zai/glm-5.3-flash","inputPrice":"0.15","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"GLM-5.3-Flash","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":"0.50","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":"0.075","cacheWritePrice":null,"category":["Fast","Text"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"GLM-5.3-FlashX","family":null,"id":"zai/glm-5.3-flashx","inputPrice":"0.37","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"GLM-5.3-FlashX","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":"1.25","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Z.AI","cacheReadPrice":null,"cacheWritePrice":null,"category":["Image"],"contextWindow":null,"creator":"Z.AI","currency":"USD","displayName":"glm-image","family":null,"id":"zai/glm-image","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"glm-image","officialDocsUrl":"https://docs.z.ai/guides/overview/pricing","officialModelUrl":"https://docs.z.ai/guides/overview/pricing","officialPricingUrl":"https://docs.z.ai/guides/overview/pricing","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"IMAGES","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"OpenAI","cacheReadPrice":"0.175","cacheWritePrice":null,"category":["Coding","Reasoning"],"contextWindow":null,"creator":"OpenAI","currency":"USD","displayName":"GPT-5.3 Codex","family":null,"id":"openai/gpt-5.3-codex","inputPrice":"1.75","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"gpt-5.3-codex","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://developers.openai.com/api/docs/pricing","outputPrice":"14","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"OpenAI","cacheReadPrice":"1","cacheWritePrice":"12.50","category":["Reasoning","Coding","Text","Multimodal"],"contextWindow":"1050000","creator":"OpenAI","currency":"USD","displayName":"GPT-6 Astra","family":null,"id":"openai/gpt-6-astra","inputPrice":"10","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"gpt-6-astra","officialDocsUrl":"https://developers.openai.com/api/docs/models","officialModelUrl":"https://developers.openai.com/api/docs/models","officialPricingUrl":"https://developers.openai.com/api/docs/pricing","outputPrice":"50","priceConditions":"另有 Long context 档（输入 $20 / 缓存 $2 / 缓存写入 $25 / 输出 $75 per 1M），阈值页面未写明，未收录为可计算价格。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"OpenAI","cacheReadPrice":"0.01","cacheWritePrice":"0.125","category":["Fast","Budget","Text"],"contextWindow":"1050000","creator":"OpenAI","currency":"USD","displayName":"GPT-6 Luna","family":null,"id":"openai/gpt-6-luna","inputPrice":"0.10","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"gpt-6-luna","officialDocsUrl":"https://developers.openai.com/api/docs/models","officialModelUrl":"https://developers.openai.com/api/docs/models","officialPricingUrl":"https://developers.openai.com/api/docs/pricing","outputPrice":"0.50","priceConditions":"另有 Long context 档（输入 $0.25 / 缓存 $0.02 / 缓存写入 $0.25 / 输出 $0.75 per 1M），阈值页面未写明。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"OpenAI","cacheReadPrice":"0.10","cacheWritePrice":"2.50","category":["Reasoning","Coding","Text"],"contextWindow":"1050000","creator":"OpenAI","currency":"USD","displayName":"GPT-6.1 Sol","family":null,"id":"openai/gpt-6.1-sol","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"gpt-6.1-sol","officialDocsUrl":"https://developers.openai.com/api/docs/models","officialModelUrl":"https://developers.openai.com/api/docs/models","officialPricingUrl":"https://developers.openai.com/api/docs/pricing","outputPrice":"10","priceConditions":"另有 Long context 档（输入 $4 / 缓存 $0.20 / 缓存写入 $5 / 输出 $15 per 1M），阈值页面未写明。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"OpenAI","cacheReadPrice":"0.05","cacheWritePrice":"1.25","category":["Reasoning","Coding","Text"],"contextWindow":"1050000","creator":"OpenAI","currency":"USD","displayName":"GPT-6.1 Terra","family":null,"id":"openai/gpt-6.1-terra","inputPrice":"1","isBuiltIn":true,"isCustom":false,"maxOutput":"128000","maxOutputTokens":"128000","name":"gpt-6.1-terra","officialDocsUrl":"https://developers.openai.com/api/docs/models/gpt-6.1-terra","officialModelUrl":"https://developers.openai.com/api/docs/models/gpt-6.1-terra","officialPricingUrl":"https://developers.openai.com/api/docs/pricing","outputPrice":"5","priceConditions":"输入不超过272,000 tokens：短上下文标准价；超过该长度：长上下文标准价。","priceLastVerifiedAt":"2026-10-31","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-31","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"xAI","cacheReadPrice":"0.50","cacheWritePrice":null,"category":["Coding","Reasoning","Text"],"contextWindow":"500000","creator":"xAI","currency":"USD","displayName":"Grok 4.7","family":null,"id":"xai/grok-4.7","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"grok-4.7","officialDocsUrl":"https://docs.x.ai/developers/models/grok-4.7","officialModelUrl":"https://docs.x.ai/developers/models/grok-4.7","officialPricingUrl":"https://docs.x.ai/developers/pricing","outputPrice":"6","priceConditions":"按提示长度分档（计算时按提示长度自动选档）：<200k 为标准档；≥200k 为长上下文档，整次请求按长上下文价（输入 $4、缓存 $1、输出 $12 per 1M）。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"xAI","cacheReadPrice":"0.2","cacheWritePrice":null,"category":["Text","Coding","Reasoning","Multimodal"],"contextWindow":"256000","creator":"xAI","currency":"USD","displayName":"Grok Build 0.1","id":"xai/grok-build-0.1","inputPrice":"1","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"grok-build-0.1","officialDocsUrl":"https://docs.x.ai/developers/models/grok-build-0.1","officialModelUrl":"https://docs.x.ai/developers/models/grok-build-0.1","officialPricingUrl":"https://docs.x.ai/developers/pricing","outputPrice":"2","priceConditions":"Global standard rates. Long context starts at >=200000 integer prompt tokens, applies to all tokens; input/cache/output 2/0.4/4 per 1M. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":null,"status":"CURRENT","supportsCache":true,"supportsCoding":true,"supportsReasoning":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Moonshot Kimi","cacheReadPrice":"0.16","cacheWritePrice":null,"category":["Text","Coding"],"contextWindow":"262144","creator":"Moonshot AI","currency":"USD","displayName":"Kimi K2.6","family":null,"id":"moonshot/kimi-k2.6","inputPrice":"0.95","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"kimi-k2.6","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.kimi.ai/docs/pricing/chat","outputPrice":"4.00","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Moonshot Kimi","cacheReadPrice":"0.19","cacheWritePrice":null,"category":["Coding","Text"],"contextWindow":"262144","creator":"Moonshot AI","currency":"USD","displayName":"Kimi K2.7 Code","family":null,"id":"moonshot/kimi-k2.7-code","inputPrice":"0.95","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"kimi-k2.7-code","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.kimi.ai/docs/pricing/chat","outputPrice":"4.00","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Moonshot Kimi","cacheReadPrice":"0.30","cacheWritePrice":"3.00","category":["Reasoning","Coding","Text"],"contextWindow":"1048576","creator":"Moonshot AI","currency":"USD","displayName":"Kimi K3","family":null,"id":"moonshot/kimi-k3","inputPrice":"3.00","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"kimi-k3","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.kimi.ai/docs/pricing/chat","outputPrice":"15.00","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Moonshot Kimi","cacheReadPrice":"0.38","cacheWritePrice":null,"category":["Coding","Fast","Text"],"contextWindow":"262144","creator":"Moonshot AI","currency":"USD","displayName":"kimi-k2.7-code-highspeed","family":null,"id":"moonshot/kimi-k2.7-code-highspeed","inputPrice":"1.90","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"kimi-k2.7-code-highspeed","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.kimi.ai/docs/pricing/chat","outputPrice":"8.00","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":"0.03","cacheWritePrice":"0.375","category":["Text","Coding"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"MiniMax-M2.5","family":null,"id":"minimax/minimax-m2.5","inputPrice":"0.3","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"MiniMax-M2.5","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.minimax.io/docs/guides/pricing-paygo","outputPrice":"1.2","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":"0.06","cacheWritePrice":"0.375","category":["Coding","Reasoning","Text"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"MiniMax-M2.7","family":null,"id":"minimax/minimax-m2.7","inputPrice":"0.3","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"MiniMax-M2.7","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.minimax.io/docs/guides/pricing-paygo","outputPrice":"1.2","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":"0.06","cacheWritePrice":"0.375","category":["Coding","Fast","Text"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"MiniMax-M2.7-highspeed","family":null,"id":"minimax/minimax-m2.7-highspeed","inputPrice":"0.6","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"MiniMax-M2.7-highspeed","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.minimax.io/docs/guides/pricing-paygo","outputPrice":"2.4","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":"0.06","cacheWritePrice":null,"category":["Reasoning","Coding","Text","Multimodal"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"MiniMax-M3","family":null,"id":"minimax/minimax-m3","inputPrice":"0.30","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"MiniMax-M3","officialDocsUrl":null,"officialModelUrl":null,"officialPricingUrl":"https://platform.minimax.io/docs/guides/pricing-paygo","outputPrice":"1.20","priceConditions":"输入 >512k tokens 档：输入 $0.60 / 输出 $2.40 / 缓存读 $0.12 per 1M。","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.02","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"256000","creator":"Mistral","currency":"USD","displayName":"Ministral 3 14B","id":"mistral/ministral-14b-2512","inputPrice":"0.2","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"ministral-14b-2512","officialDocsUrl":"https://docs.mistral.ai/models/ministral-3-14b-25-12","officialModelUrl":"https://docs.mistral.ai/models/ministral-3-14b-25-12","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"0.2","priceConditions":"Global standard USD price; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2025-12-02","status":"CURRENT","supportsCache":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.01","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"256000","creator":"Mistral","currency":"USD","displayName":"Ministral 3 3B","id":"mistral/ministral-3b-2512","inputPrice":"0.1","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"ministral-3b-2512","officialDocsUrl":"https://docs.mistral.ai/models/ministral-3-3b-25-12","officialModelUrl":"https://docs.mistral.ai/models/ministral-3-3b-25-12","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"0.1","priceConditions":"Global standard USD price; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2025-12-02","status":"CURRENT","supportsCache":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.015","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"256000","creator":"Mistral","currency":"USD","displayName":"Ministral 3 8B","id":"mistral/ministral-8b-2512","inputPrice":"0.15","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"ministral-8b-2512","officialDocsUrl":"https://docs.mistral.ai/models/ministral-3-8b-25-12","officialModelUrl":"https://docs.mistral.ai/models/ministral-3-8b-25-12","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"0.15","priceConditions":"Global standard USD price; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2025-12-02","status":"CURRENT","supportsCache":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.07","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"1000000","creator":"Mistral","currency":"USD","displayName":"Mistral Large 4","id":"mistral/mistral-large-4","inputPrice":"0.68","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"mistral-large-4","officialDocsUrl":"https://docs.mistral.ai/models/mistral-large-4-0","officialModelUrl":"https://docs.mistral.ai/models/mistral-large-4-0","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"2.09","priceConditions":"Public preview; promotional price observed 2026-10-14, expiry not verified. Recheck before spending. Original USD input/cache/output: 1.36/0.14/4.18 per 1M. Global standard endpoint; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2026-10-06","status":"PREVIEW","supportsCache":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.15","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"256000","creator":"Mistral","currency":"USD","displayName":"Mistral Medium 3.5","id":"mistral/mistral-medium-3-5","inputPrice":"1.5","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"mistral-medium-3-5","officialDocsUrl":"https://docs.mistral.ai/models/mistral-medium-3-5-26-04","officialModelUrl":"https://docs.mistral.ai/models/mistral-medium-3-5-26-04","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"7.5","priceConditions":"Global standard USD price; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2026-04-28","status":"CURRENT","supportsCache":true,"supportsCoding":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Mistral","cacheReadPrice":"0.015","cacheWritePrice":null,"category":["Text","Coding","Multimodal"],"contextWindow":"256000","creator":"Mistral","currency":"USD","displayName":"Mistral Small 4","id":"mistral/mistral-small-2603","inputPrice":"0.15","isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":null,"maxOutputTokens":null,"name":"mistral-small-2603","officialDocsUrl":"https://docs.mistral.ai/models/mistral-small-4-0-26-03","officialModelUrl":"https://docs.mistral.ai/models/mistral-small-4-0-26-03","officialPricingUrl":"https://docs.mistral.ai/inference/pricing","outputPrice":"0.6","priceConditions":"Global standard USD price; regional/batch/priority rates differ. Cache write and maximum output not verified.","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","releaseDate":"2026-03-16","status":"CURRENT","supportsCache":true,"supportsCoding":true,"supportsReasoning":true,"supportsTools":true,"supportsVision":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Meta","cacheReadPrice":null,"cacheWritePrice":null,"category":["Image"],"contextWindow":null,"creator":"Meta","currency":"USD","displayName":"muse-image-1.0","family":null,"id":"meta/muse-image-1.0","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"muse-image-1.0","officialDocsUrl":"https://dev.meta.ai/docs/models","officialModelUrl":"https://dev.meta.ai/docs/models","officialPricingUrl":"https://dev.meta.ai/docs/pricing-rate-limits","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"IMAGES","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Meta","cacheReadPrice":"0.15","cacheWritePrice":null,"category":["Text","Coding"],"contextWindow":"1048576","creator":"Meta","currency":"USD","displayName":"muse-spark-1.3","family":null,"id":"meta/muse-spark-1.3","inputPrice":"1.25","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"muse-spark-1.3","officialDocsUrl":"https://dev.meta.ai/docs/models","officialModelUrl":"https://dev.meta.ai/docs/models","officialPricingUrl":"https://dev.meta.ai/docs/pricing-rate-limits","outputPrice":"4.25","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Meta","cacheReadPrice":null,"cacheWritePrice":null,"category":["Audio"],"contextWindow":null,"creator":"Meta","currency":"USD","displayName":"muse-voice-transcribe-1.0","family":null,"id":"meta/muse-voice-transcribe-1.0","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"muse-voice-transcribe-1.0","officialDocsUrl":"https://dev.meta.ai/docs/models","officialModelUrl":"https://dev.meta.ai/docs/models","officialPricingUrl":"https://dev.meta.ai/docs/pricing-rate-limits","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"AUDIO_HOURS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Meta","cacheReadPrice":"0.20","cacheWritePrice":null,"category":["Reasoning","Coding","Text","Multimodal"],"contextWindow":"1048576","creator":"Meta","currency":"USD","displayName":"muse-wonder-1.0","family":null,"id":"meta/muse-wonder-1.0","inputPrice":"4","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"muse-wonder-1.0","officialDocsUrl":"https://dev.meta.ai/docs/models","officialModelUrl":"https://dev.meta.ai/docs/models","officialPricingUrl":"https://dev.meta.ai/docs/pricing-rate-limits","outputPrice":"20","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":true,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"NVIDIA","cacheReadPrice":null,"cacheWritePrice":null,"category":["Text"],"contextWindow":null,"creator":"NVIDIA","currency":"USD","displayName":"nemotron-3-ultra-550b-a55b","family":null,"id":"nvidia/nemotron-3-ultra-550b-a55b","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"nemotron-3-ultra-550b-a55b","officialDocsUrl":"https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/modelcard","officialModelUrl":"https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/modelcard","officialPricingUrl":"https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/modelcard","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"NVIDIA","cacheReadPrice":null,"cacheWritePrice":null,"category":["Coding","Text"],"contextWindow":null,"creator":"NVIDIA","currency":"USD","displayName":"nemotron-3.5-lightning-30b-a3b","family":null,"id":"nvidia/nemotron-3.5-lightning-30b-a3b","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"nemotron-3.5-lightning-30b-a3b","officialDocsUrl":"https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard","officialModelUrl":"https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard","officialPricingUrl":"https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Cohere","cacheReadPrice":null,"cacheWritePrice":null,"category":["Text","Coding"],"contextWindow":"256000","creator":"Cohere","currency":"USD","displayName":"North Mini Code","id":"cohere/north-mini-code-1-0","inputPrice":null,"isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":"64000","maxOutputTokens":"64000","name":"north-mini-code-1-0","officialDocsUrl":"https://docs.cohere.com/docs/north-mini-code-1.0","officialModelUrl":"https://docs.cohere.com/docs/north-mini-code-1.0","officialPricingUrl":"https://docs.cohere.com/docs/north-mini-code-1.0","outputPrice":null,"priceConditions":"Official API evaluation is free until key rate limits; production deployment may require a Model Vault/sales contract. No universal production token tariff verified: prices and cache support remain null.","priceLastVerifiedAt":null,"pricingUnit":"MILLION_TOKENS","releaseDate":null,"status":"CURRENT","supportsCache":null,"supportsCoding":true,"supportsReasoning":true,"supportsTools":true,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Cohere","cacheReadPrice":null,"cacheWritePrice":null,"category":["Text","Translation"],"contextWindow":"16000","creator":"Cohere","currency":"USD","displayName":"North Small Translate","id":"cohere/north-small-translate-1-0","inputPrice":null,"isBuiltIn":true,"isCustom":false,"isOpenWeight":true,"maxOutput":"16000","maxOutputTokens":"16000","name":"north-small-translate-1-0","officialDocsUrl":"https://docs.cohere.com/docs/north-small-translate-1.0","officialModelUrl":"https://docs.cohere.com/docs/north-small-translate-1.0","officialPricingUrl":"https://docs.cohere.com/docs/north-small-translate-1.0","outputPrice":null,"priceConditions":"Official API evaluation is free until key rate limits; production deployment may require a Model Vault/sales contract. No universal production token tariff verified: prices and cache support remain null.","priceLastVerifiedAt":null,"pricingUnit":"MILLION_TOKENS","releaseDate":null,"status":"CURRENT","supportsCache":null,"verifiedAt":"2026-10-14","enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Alibaba Qwen (Model Studio)","cacheReadPrice":null,"cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":null,"creator":"Alibaba Cloud","currency":"USD","displayName":"qwen3.7-max","family":null,"id":"alibaba/qwen3.7-max","inputPrice":"2.5","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"qwen3.7-max","officialDocsUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialModelUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialPricingUrl":"https://www.alibabacloud.com/help/en/model-studio/model-pricing","outputPrice":"7.5","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"LEGACY","supportsCache":false,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Alibaba Qwen (Model Studio)","cacheReadPrice":null,"cacheWritePrice":null,"category":["Text","Coding"],"contextWindow":"1000000","creator":"Alibaba Cloud","currency":"USD","displayName":"qwen3.7-plus","family":null,"id":"alibaba/qwen3.7-plus","inputPrice":"0.4","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"qwen3.7-plus","officialDocsUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialModelUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialPricingUrl":"https://www.alibabacloud.com/help/en/model-studio/billing-for-model-studio","outputPrice":"1.6","priceConditions":"国际档 0<Token≤256K；256K–1M 档为 $1.2/$4.8","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Alibaba Qwen (Model Studio)","cacheReadPrice":null,"cacheWritePrice":null,"category":["Fast","Text"],"contextWindow":"1000000","creator":"Alibaba Cloud","currency":"USD","displayName":"qwen3.8-flash","family":null,"id":"alibaba/qwen3.8-flash","inputPrice":"0.15","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"qwen3.8-flash","officialDocsUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialModelUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialPricingUrl":"https://www.alibabacloud.com/help/en/model-studio/billing-for-model-studio","outputPrice":"0.47","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Alibaba Qwen (Model Studio)","cacheReadPrice":null,"cacheWritePrice":null,"category":["Reasoning","Coding","Text"],"contextWindow":null,"creator":"Alibaba Cloud","currency":"USD","displayName":"qwen3.8-max","family":null,"id":"alibaba/qwen3.8-max","inputPrice":"2","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"qwen3.8-max","officialDocsUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialModelUrl":"https://www.alibabacloud.com/help/en/model-studio/models","officialPricingUrl":"https://www.alibabacloud.com/help/en/model-studio/model-pricing","outputPrice":"6","priceLastVerifiedAt":"2026-10-13","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":false,"verifiedAt":"2026-10-13","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"Perplexity","cacheReadPrice":"0.0625","cacheWritePrice":null,"category":["Text"],"contextWindow":null,"creator":"Perplexity","currency":"USD","displayName":"sonar","family":null,"id":"perplexity/sonar","inputPrice":"0.25","isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"sonar","officialDocsUrl":"https://docs.perplexity.ai/docs/agent-api/models","officialModelUrl":"https://docs.perplexity.ai/docs/agent-api/models","officialPricingUrl":"https://docs.perplexity.ai/docs/agent-api/models","outputPrice":"2.50","priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_TOKENS","status":"CURRENT","supportsCache":true,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":null,"cacheWritePrice":null,"category":["Audio"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"speech-2.8-hd","family":null,"id":"minimax/speech-2.8-hd","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"speech-2.8-hd","officialDocsUrl":"https://platform.minimax.io/docs/pricing/overview","officialModelUrl":"https://platform.minimax.io/docs/pricing/overview","officialPricingUrl":"https://platform.minimax.io/docs/pricing/overview","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_CHARS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false},{"apiProvider":"MiniMax","cacheReadPrice":null,"cacheWritePrice":null,"category":["Audio","Fast"],"contextWindow":null,"creator":"MiniMax","currency":"USD","displayName":"speech-2.8-turbo","family":null,"id":"minimax/speech-2.8-turbo","inputPrice":null,"isBuiltIn":true,"isCustom":false,"maxOutput":null,"maxOutputTokens":null,"name":"speech-2.8-turbo","officialDocsUrl":"https://platform.minimax.io/docs/pricing/overview","officialModelUrl":"https://platform.minimax.io/docs/pricing/overview","officialPricingUrl":"https://platform.minimax.io/docs/pricing/overview","outputPrice":null,"priceLastVerifiedAt":"2026-10-14","pricingUnit":"MILLION_CHARS","status":"CURRENT","supportsCache":false,"supportsTools":null,"verifiedAt":"2026-10-14","version":null,"enabled":true,"hidden":false,"favorite":false,"featured":false,"default":false}],"providers":["Alibaba Qwen (Model Studio)","Anthropic","Cohere","DeepSeek","Gemini API","Meta","MiniMax","Mistral","Moonshot Kimi","NVIDIA","OpenAI","Perplexity","xAI","Z.AI"],"providerCounts":{"Alibaba Qwen (Model Studio)":4,"Anthropic":8,"Cohere":3,"DeepSeek":2,"Gemini API":10,"Meta":4,"MiniMax":6,"Mistral":6,"Moonshot Kimi":4,"NVIDIA":2,"OpenAI":5,"Perplexity":1,"xAI":2,"Z.AI":6},"settings":{"alerts":{"creditsExpiringDays":30,"highDailySpend":null,"spendSpikeMultiplier":"2"},"costGuard":{"mode":"BLOCK","threshold":null},"defaultBudget":"100","defaultCacheRatio":"0.9","defaultCurrency":"USD","defaultInputRatio":"0.8","defaultOutputRatio":"0.2","exchangeRateSource":"UNAVAILABLE","exchangeRateUpdatedAt":null,"exchangeRates":{"CAD":null,"CNY":null,"USD":"1"},"failMode":"FAIL_CLOSED","numberFormat":"compact","providerWalletMapping":{"AWS Bedrock":"AWS","Anthropic API":"Anthropic","Azure OpenAI":"Azure","Google Vertex":"Google Cloud","OpenAI API":"OpenAI"},"recentModels":[],"scheduledSync":{"enabled":false,"reason":"No scheduler is connected","status":"UNSUPPORTED"},"theme":"dark","walletStrategy":"MANUAL_PRIORITY"},"wallets":[{"balanceSource":"MANUAL","connectionStatus":"UNCONNECTED","currency":"USD","currentBalance":"312.40","eligibleModels":[],"eligibleProviders":[],"eligibleServices":[],"id":"bd0da23393b44435a0ed8c9bf6fa2b6c","initialCredit":"500","lastSyncedAt":null,"limits":{},"lowBalanceThreshold":"10","name":"Acme OpenAI Budget","notes":"Synthetic demo credit pool for Codex & GPT workflows","priority":1,"provider":"OpenAI","reservedBalance":"0","restrictions":"","type":"MANUAL","userId":"local","walletId":"bd0da23393b44435a0ed8c9bf6fa2b6c","availableBalance":"312.40","debt":"0"},{"balanceSource":"MANUAL","connectionStatus":"UNCONNECTED","currency":"USD","currentBalance":"248.85","eligibleModels":[],"eligibleProviders":[],"eligibleServices":[],"id":"efb7142f3a884323b73d2f074a2eb7d8","initialCredit":"400","lastSyncedAt":null,"limits":{},"lowBalanceThreshold":"10","name":"Nova Anthropic Pool","notes":"Synthetic demo credit pool for Claude Code & API tasks","priority":1,"provider":"Anthropic","reservedBalance":"0","restrictions":"","type":"MANUAL","userId":"local","walletId":"efb7142f3a884323b73d2f074a2eb7d8","availableBalance":"248.85","debt":"0"},{"balanceSource":"MANUAL","connectionStatus":"UNCONNECTED","currency":"USD","currentBalance":"219.60","eligibleModels":[],"eligibleProviders":[],"eligibleServices":[],"id":"fb57961755444e389b98a4b46bcaf5dd","initialCredit":"300","lastSyncedAt":null,"limits":{},"lowBalanceThreshold":"10","name":"Atlas Cloud Credits","notes":"Synthetic demo credit pool for Gemini Pro/Flash runs","priority":1,"provider":"Google Cloud","reservedBalance":"0","restrictions":"","type":"MANUAL","userId":"local","walletId":"fb57961755444e389b98a4b46bcaf5dd","availableBalance":"219.60","debt":"0"}],"dashboard":{"periods":{"today":{"cost":"0","tokens":"0","requests":0},"7d":{"cost":"0","tokens":"0","requests":0},"30d":{"cost":"0","tokens":"0","requests":0}},"totalWalletBalanceUSD":"780.85","walletsMissingExchangeRate":[],"groups":{"provider":[],"modelId":[],"agentId":[],"gateId":[],"walletId":[],"sessionId":[]},"creditsExpiringSoon":[],"estimatedDaysRemaining":null,"cacheSavings":"0","cacheSavingsStatus":"PRICING_SNAPSHOT_BASELINE","simulationIncluded":false},"adapters":{"AWS":{"status":"UNCONNECTED","balanceApi":"GetCredits"},"others":{"status":"UNSUPPORTED"}},"integration":{"mode":"ISOLATED_SIMULATION","productionConnected":false}},"ledger":{"transactions":[{"amount":"219.60","balanceAfter":"219.60","balanceBefore":"0","createdAt":"2026-12-05T19:38:08.108155+00:00","currency":"USD","id":"cc7ac119bef44c5f9d6a0f21a421f33c","requestId":null,"type":"CREDIT","walletId":"fb57961755444e389b98a4b46bcaf5dd"},{"amount":"248.85","balanceAfter":"248.85","balanceBefore":"0","createdAt":"2026-12-05T19:38:08.107812+00:00","currency":"USD","id":"6e7e59db0e384155976735e6440d153e","requestId":null,"type":"CREDIT","walletId":"efb7142f3a884323b73d2f074a2eb7d8"},{"amount":"312.40","balanceAfter":"312.40","balanceBefore":"0","createdAt":"2026-12-05T19:38:08.107390+00:00","currency":"USD","id":"8806c6c627df4d878739edcd9bbda7b1","requestId":null,"type":"CREDIT","walletId":"bd0da23393b44435a0ed8c9bf6fa2b6c"}]},"reservations":{"reservations":[]}};

  // Deterministic PRNG so numbers are crisp, realistic, and reproducible
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function roundTo(val, digits) {
    const p = Math.pow(10, digits);
    return Math.round(val * p) / p;
  }

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function dayKey(tsSec) {
    const d = new Date(tsSec * 1000);
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }

  function monthKey(tsSec) {
    const d = new Date(tsSec * 1000);
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1);
  }

  function isoAt(tsSec) {
    return new Date(tsSec * 1000).toISOString();
  }

  function getLang() {
    try {
      return localStorage.getItem('cg-lang') === 'en' ? 'en' : 'zh';
    } catch (_e) {
      return 'zh';
    }
  }

  // =========================================================================
  // 1. SYNTHETIC LEDGER & PRICING ENGINE (Anchored dynamically to Date.now())
  // =========================================================================
  const NOW_SEC = Math.floor(Date.now() / 1000);
  const TODAY_MIDNIGHT = (() => {
    const d = new Date(NOW_SEC * 1000);
    d.setHours(0, 0, 0, 0);
    return Math.floor(d.getTime() / 1000);
  })();

  const PROJECTS = [
    { name: 'Acme Studio', root: '/workspace/acme-studio' },
    { name: 'Nova API', root: '/workspace/nova-api' },
    { name: 'Atlas Engine', root: '/workspace/atlas-engine' },
    { name: 'Pulse UI', root: '/workspace/pulse-ui' },
    { name: 'Orbit Docs', root: '/workspace/orbit-docs' },
  ];

  // Prices per 1M tokens: [input, output, cache_read, cache_write]
  // actual = configured billing mode (discounts + free local router)
  // official = official API list price
  const MODEL_CATALOG = {
    claude: [
      { model: 'claude-sonnet-4-5', weight: 0.56, tps: [56, 94], cacheHit: [0.68, 0.89], actual: [2.4, 12.0, 0.24, 3.0], official: [3.0, 15.0, 0.30, 3.75], freeActual: false, effort: 'high' },
      { model: 'claude-opus-4-5', weight: 0.24, tps: [34, 58], cacheHit: [0.64, 0.86], actual: [11.5, 57.5, 1.15, 14.3], official: [15.0, 75.0, 1.50, 18.75], freeActual: false, effort: 'xhigh' },
      { model: 'claude-haiku-4-5', weight: 0.20, tps: [112, 168], cacheHit: [0.58, 0.82], actual: [0.64, 3.2, 0.064, 0.8], official: [0.80, 4.0, 0.08, 1.0], freeActual: false, effort: null },
    ],
    codex: [
      { model: 'gpt-5.3-codex', weight: 0.65, tps: null, cacheHit: [0.62, 0.85], actual: [1.6, 12.8, 0.20, 1.6], official: [2.5, 20.0, 0.31, 2.5], freeActual: false, effort: 'high' },
      { model: 'gpt-5.2-codex', weight: 0.35, tps: null, cacheHit: [0.55, 0.80], actual: [1.1, 8.8, 0.14, 1.1], official: [1.75, 14.0, 0.22, 1.75], freeActual: false, effort: 'medium' },
    ],
    gemini: [
      { model: 'gemini-2.5-pro', weight: 0.54, tps: [62, 98], cacheHit: [0.59, 0.84], actual: [1.0, 8.0, 0.25, 1.0], official: [1.25, 10.0, 0.31, 1.25], freeActual: false, effort: 'high' },
      { model: 'gemini-2.5-flash', weight: 0.46, tps: [122, 186], cacheHit: [0.52, 0.78], actual: [0.24, 2.0, 0.06, 0.24], official: [0.30, 2.5, 0.075, 0.30], freeActual: false, effort: 'low' },
    ],
    deepseek: [
      { model: 'deepseek-chat', weight: 0.62, tps: [44, 72], cacheHit: [0.66, 0.88], actual: [0.14, 0.55, 0.014, 0.14], official: [0.27, 1.10, 0.07, 0.27], freeActual: false, effort: null },
      { model: 'deepseek-reasoner', weight: 0.38, tps: [31, 52], cacheHit: [0.54, 0.79], actual: [0.28, 1.10, 0.07, 0.28], official: [0.55, 2.19, 0.14, 0.55], freeActual: false, effort: 'high' },
    ],
    router: [
      { model: 'qwen3-coder-32b', weight: 0.44, tps: [78, 128], cacheHit: [0.45, 0.74], actual: [0, 0, 0, 0], official: [0.40, 1.20, 0.10, 0.40], freeActual: true, effort: null },
      { model: 'llama-4-scout:free', weight: 0.34, tps: [96, 152], cacheHit: [0.40, 0.68], actual: [0, 0, 0, 0], official: [0.25, 0.80, 0.06, 0.25], freeActual: true, effort: null },
      { model: 'deepseek-r1-distill:free', weight: 0.22, tps: [64, 108], cacheHit: [0.38, 0.65], actual: [0, 0, 0, 0], official: [0.35, 1.10, 0.08, 0.35], freeActual: true, effort: 'medium' },
    ],
  };

  const PLAT_ORDER = ['claude', 'codex', 'gemini', 'deepseek', 'router'];
  const PLAT_WEIGHTS = [0.33, 0.24, 0.19, 0.12, 0.12];

  function pickWeighted(rng, items, weights) {
    let r = rng();
    for (let i = 0; i < items.length; i++) {
      r -= weights[i];
      if (r <= 0) return items[i];
    }
    return items[items.length - 1];
  }

  function generateSyntheticTurns() {
    const rng = mulberry32(20261205);
    const turns = [];
    const nowDate = new Date(NOW_SEC * 1000);
    const curYear = nowDate.getFullYear();
    const curMonth = nowDate.getMonth(); // 0..11

    // Intentionally leave 1 full calendar month empty (3 months ago) so year/total
    // hitrate chart clearly demonstrates Fritsch-Carlson monotone cubic spline
    // broken segment (.chart-gap) without dropping to 0%.
    const gapDate = new Date(curYear, curMonth - 3, 1);
    const gapMonthKey = gapDate.getFullYear() + '-' + pad2(gapDate.getMonth() + 1);

    let seq = 1;
    function pushTurn(tsSec, platOpt) {
      const mk = monthKey(tsSec);
      if (mk === gapMonthKey) return;
      const plat = platOpt || pickWeighted(rng, PLAT_ORDER, PLAT_WEIGHTS);
      const specs = MODEL_CATALOG[plat];
      const spec = pickWeighted(rng, specs, specs.map(s => s.weight));
      const proj = PROJECTS[Math.floor(rng() * PROJECTS.length)];

      const isFailed = rng() < 0.028;
      const baseInp = plat === 'claude' ? 28000 + Math.floor(rng() * 68000)
        : plat === 'codex' ? 24000 + Math.floor(rng() * 54000)
        : plat === 'gemini' ? 22000 + Math.floor(rng() * 76000)
        : plat === 'deepseek' ? 14000 + Math.floor(rng() * 42000)
        : 10000 + Math.floor(rng() * 34000);
      const hitRatio = spec.cacheHit[0] + rng() * (spec.cacheHit[1] - spec.cacheHit[0]);
      const cached = Math.floor(baseInp * hitRatio);
      const rem = Math.max(0, baseInp - cached);
      const cacheWrite = plat === 'claude' ? Math.floor(rem * (0.28 + rng() * 0.24)) : Math.floor(rem * 0.08);
      const uncached = Math.max(0, baseInp - cached - cacheWrite);
      const outTok = isFailed ? 0 : (420 + Math.floor(rng() * 3200));

      let durationMs = null;
      if (spec.tps && !isFailed) {
        const tps = spec.tps[0] + rng() * (spec.tps[1] - spec.tps[0]);
        const ttft = 320 + Math.floor(rng() * 640);
        durationMs = Math.max(450, Math.round(ttft + (outTok / tps) * 1000));
      } else if (spec.tps && isFailed) {
        durationMs = 1200 + Math.floor(rng() * 2400);
      }

      const hasGate = (plat === 'claude' || plat === 'codex' || plat === 'gemini') && rng() < 0.55;
      const beforeEst = hasGate ? Math.round(baseInp * (1.75 + rng() * 0.75)) : null;
      const afterEst = hasGate ? Math.round(beforeEst * (0.36 + rng() * 0.14)) : null;

      const id = 'cg-demo-' + plat.slice(0, 3) + '-' + String(seq++).padStart(5, '0');
      turns.push({
        id,
        at: tsSec,
        platform: plat,
        client_platform: plat === 'router' ? 'router' : (hasGate ? 'gate_proxy' : plat),
        model: spec.model,
        original_model: spec.model,
        reasoning_effort: spec.effort,
        project: proj.name,
        root: proj.root,
        ready: 1,
        sent: 1,
        exit_code: isFailed ? 1 : 0,
        status: isFailed ? 'failed' : 'success',
        actual_input: baseInp,
        actual_output: outTok,
        cached,
        uncached_input: uncached,
        cache_write: cacheWrite,
        jev_tokens: hasGate ? 640 + Math.floor(rng() * 520) : 0,
        before_est: beforeEst,
        after_est: afterEst,
        saved_estimated: hasGate ? (beforeEst - afterEst) : null,
        duration_ms: durationMs,
        source: plat === 'router' ? 'router' : (hasGate ? 'gate_proxy' : 'usage_import'),
        _spec: spec,
      });
    }

    // Today: 28 turns spread cleanly from local midnight to NOW_SEC
    const elapsedToday = Math.max(1800, NOW_SEC - TODAY_MIDNIGHT);
    for (let i = 0; i < 28; i++) {
      const ts = TODAY_MIDNIGHT + Math.floor((elapsedToday * (i + 0.5)) / 28);
      pushTurn(Math.min(NOW_SEC - 30, ts), PLAT_ORDER[i % PLAT_ORDER.length]);
    }

    // Days 1..6 ago (completing the 7-day window): 14 turns per day
    for (let d = 1; d <= 6; d++) {
      const dayBase = TODAY_MIDNIGHT - d * 86400;
      for (let i = 0; i < 14; i++) {
        const ts = dayBase + 8 * 3600 + Math.floor(rng() * 14 * 3600);
        pushTurn(ts, i < 5 ? PLAT_ORDER[i] : null);
      }
    }

    // Days 7..29 ago (completing the 30-day window): 6 turns per day
    for (let d = 7; d <= 29; d++) {
      const dayBase = TODAY_MIDNIGHT - d * 86400;
      for (let i = 0; i < 6; i++) {
        const ts = dayBase + 9 * 3600 + Math.floor(rng() * 13 * 3600);
        pushTurn(ts, null);
      }
    }

    // Historical months M-1 through M-11 (skipping M-3 intentionally so BOTH
    // 'year' daily and 'total' monthly hitrate charts show 1 crisp gap month!)
    for (let mOff = 1; mOff <= 11; mOff++) {
      if (mOff === 3) continue; // Intentional gap month!
      const mStart = new Date(curYear, curMonth - mOff, 1);
      const mEnd = new Date(curYear, curMonth - mOff + 1, 0);
      const daysInMonth = mEnd.getDate();
      for (let dayNum = 1; dayNum <= daysInMonth; dayNum++) {
        const dt = new Date(mStart.getFullYear(), mStart.getMonth(), dayNum, 11 + (dayNum % 8), (dayNum * 13) % 60, 0);
        const ts = Math.floor(dt.getTime() / 1000);
        // Avoid duplicating days already densely populated in the last 30 days
        if (ts < TODAY_MIDNIGHT - 29 * 86400) {
          pushTurn(ts, PLAT_ORDER[(dayNum + mOff) % PLAT_ORDER.length]);
          if (dayNum % 3 === 0) {
            pushTurn(ts + 3600 * 3, null);
          }
        }
      }
    }

    turns.sort((a, b) => b.at - a.at);
    return { turns, gapMonthKey };
  }

  const GENERATED = generateSyntheticTurns();
  const ALL_TURNS = GENERATED.turns;
  const GAP_MONTH_KEY = GENERATED.gapMonthKey;
  const TURN_BY_ID = new Map(ALL_TURNS.map(t => [t.id, t]));

  // Synthetic A/B compression comparison benchmarks (same-task full vs gate)
  const AB_BENCHMARKS = [
    { platform: 'claude', baseline_input: 1420000, filtered_input: 548000, pairs: 18 },
    { platform: 'codex', baseline_input: 980000, filtered_input: 396000, pairs: 12 },
    { platform: 'gemini', baseline_input: 640000, filtered_input: 274000, pairs: 8 },
  ];

  // Runtime mutable demo state
  const state = {
    costMode: 'actual',
    statsVersion: 1,
    hotkey: 'Meta+Shift+G',
    butlerSettings: {
      provider: 'claude',
      model: 'claude-sonnet-4-5',
      effort: 'medium',
      auto_summary: true,
    },
    usageAlert: {
      enabled: true,
      daily_usd: 25,
      weekly_usd: 120,
      notify: true,
    },
    memoryQueue: {
      available: true,
      pending: 2,
      draining: false,
      flush_requested: false,
      paused: false,
      last_processed_at: NOW_SEC - 1420,
      message: '',
    },
    memoryStamp: isoAt(NOW_SEC - 960),
    routerSettings: {
      port: 18193,
      autostartServer: true,
      backgroundOnClose: true,
      debugLogging: false,
    },
    routerLocalKey: 'cg-demo-local-key-8f4a9c2e1b7d',
  };

  function calcTurnCost(turn, mode) {
    const p = mode === 'official' ? turn._spec.official : turn._spec.actual;
    const costActual =
      ((turn.uncached_input || 0) * p[0] +
        (turn.actual_output || 0) * p[1] +
        (turn.cached || 0) * p[2] +
        (turn.cache_write || 0) * p[3]) /
      1e6;
    const costWithoutCache =
      ((turn.actual_input || 0) * p[0] + (turn.actual_output || 0) * p[1]) / 1e6;
    const cacheSaved = Math.max(0, costWithoutCache - costActual);
    const costBefore = turn.before_est ? (turn.before_est * p[0]) / 1e6 : 0;
    const costAfter = turn.after_est ? (turn.after_est * p[0]) / 1e6 : 0;
    const isFree = mode === 'actual' && !!turn._spec.freeActual;
    return { costActual, costWithoutCache, cacheSaved, costBefore, costAfter, isFree };
  }

  function speedStats(speeds, outSum, durSum) {
    if (!speeds.length || durSum <= 0) {
      return {
        speed_samples: 0,
        tps_avg: null,
        tps_median: null,
        tps_p10: null,
        tps_p90: null,
      };
    }
    const sorted = speeds.slice().sort((a, b) => a - b);
    const pct = q => {
      const idx = Math.min(sorted.length - 1, Math.max(0, Math.floor(q * (sorted.length - 1))));
      return roundTo(sorted[idx], 1);
    };
    return {
      speed_samples: sorted.length,
      tps_avg: roundTo(outSum / (durSum / 1000), 1),
      tps_median: pct(0.5),
      tps_p10: pct(0.1),
      tps_p90: pct(0.9),
    };
  }

  function serializeTurn(t, mode) {
    const c = calcTurnCost(t, mode);
    const tps = t.duration_ms && t.actual_output > 0 && t.status === 'success'
      ? roundTo(t.actual_output / (t.duration_ms / 1000), 1)
      : null;
    return {
      id: t.id,
      at: t.at,
      platform: t.platform,
      client_platform: t.client_platform,
      model: t.model,
      original_model: t.original_model,
      reasoning_effort: t.reasoning_effort,
      status: t.status,
      actual_input: t.actual_input,
      actual_output: t.actual_output,
      cached: t.cached,
      uncached_input: t.uncached_input,
      cache_write: t.cache_write,
      jev_tokens: t.jev_tokens,
      before_est: t.before_est,
      after_est: t.after_est,
      saved_estimated: t.saved_estimated,
      duration_ms: t.duration_ms,
      tps,
      cost_usd: roundTo(c.costActual, 6),
      priced: true,
      free: c.isFree,
      source: t.source,
    };
  }

  function makeAgg() {
    return {
      requests: 0,
      measured_requests: 0,
      failed_requests: 0,
      pending_requests: 0,
      prepared_requests: 0,
      blocked_requests: 0,
      input_tokens: 0,
      output_tokens: 0,
      cached_tokens: 0,
      jev_tokens: 0,
      before_est: 0,
      after_est: 0,
      latency_sum: 0,
      timed_requests: 0,
      speed_out_sum: 0,
      speed_dur_sum: 0,
      speeds: [],
      ub_uncached: 0,
      ub_cache_write: 0,
      ub_cached: 0,
      ub_total_input: 0,
      ub_output: 0,
      cache_hit_input: 0,
      cache_hit_cached: 0,
      cost_before: 0,
      cost_after: 0,
      cost_actual: 0,
      cost_without_cache: 0,
      cache_saved: 0,
      free_tokens: 0,
      free_requests: 0,
      local_router_tokens: 0,
      local_router_requests: 0,
    };
  }

  function addTurnToAgg(a, t, c) {
    a.requests += 1;
    a.measured_requests += 1;
    if (t.status === 'failed') a.failed_requests += 1;
    a.input_tokens += t.actual_input;
    a.output_tokens += t.actual_output;
    a.cached_tokens += t.cached;
    a.jev_tokens += t.jev_tokens || 0;
    if (t.before_est) a.before_est += t.before_est;
    if (t.after_est) a.after_est += t.after_est;
    if (t.duration_ms) {
      a.latency_sum += t.duration_ms;
      a.timed_requests += 1;
      if (t.status === 'success' && t.actual_output > 0) {
        a.speed_out_sum += t.actual_output;
        a.speed_dur_sum += t.duration_ms;
        a.speeds.push(t.actual_output / (t.duration_ms / 1000));
      }
    }
    a.ub_uncached += t.uncached_input;
    a.ub_cache_write += t.cache_write;
    a.ub_cached += t.cached;
    a.ub_total_input += t.actual_input;
    a.ub_output += t.actual_output;
    a.cache_hit_input += t.actual_input;
    a.cache_hit_cached += t.cached;
    a.cost_before += c.costBefore;
    a.cost_after += c.costAfter;
    a.cost_actual += c.costActual;
    a.cost_without_cache += c.costWithoutCache;
    a.cache_saved += c.cacheSaved;
    if (c.isFree) {
      a.free_tokens += t.actual_input + t.actual_output;
      a.free_requests += 1;
    }
    if (t.platform === 'router') {
      a.local_router_tokens += t.actual_input + t.actual_output;
      a.local_router_requests += 1;
    }
  }

  function finalizeAgg(a) {
    const costActual = roundTo(a.cost_actual, 6);
    const costWithout = roundTo(a.cost_without_cache, 6);
    const cacheSaved = roundTo(a.cache_saved, 6);
    return {
      requests: a.requests,
      measured_requests: a.measured_requests,
      failed_requests: a.failed_requests,
      pending_requests: 0,
      prepared_requests: 0,
      blocked_requests: 0,
      input_tokens: a.input_tokens,
      output_tokens: a.output_tokens,
      cached_tokens: a.cached_tokens,
      jev_tokens: a.jev_tokens,
      actual_tokens: a.input_tokens + a.output_tokens + a.jev_tokens,
      estimated_before: a.before_est,
      estimated_after: a.after_est,
      estimated_saved: a.before_est - a.after_est,
      estimated_reduction_pct: a.before_est ? roundTo((100 * (a.before_est - a.after_est)) / a.before_est, 2) : null,
      mean_ms: a.timed_requests ? roundTo(a.latency_sum / a.timed_requests, 2) : null,
      timed_requests: a.timed_requests,
      ...speedStats(a.speeds, a.speed_out_sum, a.speed_dur_sum),
      uncached_input_tokens: a.ub_uncached,
      cache_write_tokens: a.ub_cache_write,
      cache_tokens: a.ub_cached + a.ub_cache_write,
      model_tokens: a.ub_total_input + a.ub_output,
      cache_hit_input_tokens: a.cache_hit_input,
      cache_hit_cached_tokens: a.cache_hit_cached,
      cache_hit_pct: a.cache_hit_input > 0 ? roundTo((100 * a.cache_hit_cached) / a.cache_hit_input, 2) : null,
      cost_before_usd: roundTo(a.cost_before, 6),
      cost_after_est_usd: roundTo(a.cost_after, 6),
      cost_actual_usd: costActual,
      cost_without_cache_usd: costWithout,
      cache_saved_usd: cacheSaved,
      cache_cost_saved_pct: costWithout > 0 ? roundTo((100 * cacheSaved) / costWithout, 2) : null,
      unpriced_requests: 0,
      unpriced_tokens: 0,
      free_tokens: a.free_tokens,
      free_requests: a.free_requests,
      local_router_tokens: a.local_router_tokens,
      local_router_requests: a.local_router_requests,
    };
  }

  // Synthetic Workbench, Audit, Gate Tasks, Logs
  const WORKBENCH_ROWS = [
    { project: 'Acme Studio', root: '/workspace/acme-studio', doing: true, source: '共享 Memory OS', updated: isoAt(NOW_SEC - 1800), done: 'Completed GPU-composited timeline scrubbing & keyboard chord map', next: 'Add WebCodecs export worker and frame-accurate audio waveforms' },
    { project: 'Nova API', root: '/workspace/nova-api', doing: true, source: '共享 Memory OS', updated: isoAt(NOW_SEC - 5400), done: 'Migrated rate limiter to sliding-window Lua script (p99 < 1.8ms)', next: 'Ship webhook retry backoff + idempotency key audit endpoint' },
    { project: 'Atlas Engine', root: '/workspace/atlas-engine', doing: false, source: '共享 Memory OS', updated: isoAt(NOW_SEC - 22000), done: 'Landed incremental spatial hash rebuild for 10k active entities', next: 'Profile shadow atlas allocation under dynamic camera zooms' },
    { project: 'Pulse UI', root: '/workspace/pulse-ui', doing: false, source: '共享 Memory OS', updated: isoAt(NOW_SEC - 68000), done: 'Unified design tokens across dark/warm themes with zero FOUC', next: 'Audit ARIA keyboard navigation in nested command palette' },
    { project: 'Orbit Docs', root: '/workspace/orbit-docs', doing: false, source: '本机登记', updated: isoAt(NOW_SEC - 140000), done: 'Published interactive OpenAPI playground & bilingual migration guide', next: 'Automate broken-link check in CI' },
  ];

  const AUDIT_ROWS = [
    { file: '~/.local/state/context-gate/access-token', label: '本地网关访问令牌', mode: '0600', has_key: true, target: '127.0.0.1 loopback', warn: '' },
    { file: '~/.local/state/context-gate/prices.json', label: '模型单价规则表', mode: '0600', has_key: false, target: '本地只读配置', warn: '' },
    { file: '~/.local/state/context-gate/router-quota-cache.json', label: '路由额度脱敏快照', mode: '0600', has_key: false, target: '脱敏缓存', warn: '' },
    { file: '~/.local/state/context-gate/evidence/evidence.jsonl', label: '只追加哈希链证据账本', mode: '0600', has_key: false, target: 'SHA-256 哈希链', warn: '' },
  ];

  const GATE_TASKS = [
    {
      task_id: 'a4f91c20-8b11-4d9a-9e01-7c2f9001a101',
      display_status: 'running',
      status: 'running',
      platform: 'claude',
      model: 'claude-sonnet-4-5',
      root: '/workspace/acme-studio',
      mode: 'turn-by-turn',
      pack_mode: 'filtered',
      force_gate: false,
      started_at: NOW_SEC - 420,
      ended_at: null,
      exit_code: null,
      output: '/workspace/acme-studio/.gate-out/pack-a4f91c20.json',
      request: 'Refactor Canvas 2D timeline renderer to batch waveform bars per track and add zoom-to-cursor inertia.',
      estimates: { before: 184200, after: 62400, pct: 66.1, cost_usd: 0.42 },
      turns: [
        { turn: 1, input: 41200, output: 1890, cached: 29400, duration_ms: 4820 },
        { turn: 2, input: 44800, output: 2140, cached: 37100, duration_ms: 5190 },
      ],
      stream: [
        { at: NOW_SEC - 418, type: 'pack', summary: 'Jev selected 11/64 files (66.1% reduction), Core Memory preserved verbatim.' },
        { at: NOW_SEC - 310, type: 'turn', summary: 'Turn 1 completed · 41.2k in / 1.89k out · cache hit 71.4%' },
        { at: NOW_SEC - 140, type: 'turn', summary: 'Turn 2 running verification test suite…' },
      ],
    },
    {
      task_id: 'b8c32e10-4a02-4f18-8c22-1a9d4402b202',
      display_status: 'done',
      status: 'done',
      platform: 'codex',
      model: 'gpt-5.3-codex',
      root: '/workspace/nova-api',
      mode: 'turn-by-turn',
      pack_mode: 'filtered',
      force_gate: false,
      started_at: NOW_SEC - 3600,
      ended_at: NOW_SEC - 3180,
      exit_code: 0,
      output: '/workspace/nova-api/.gate-out/pack-b8c32e10.json',
      request: 'Implement sliding-window rate limiter middleware with burst tolerance and unit tests.',
      estimates: { before: 148900, after: 54300, pct: 63.5, cost_usd: 0.31 },
      turns: [
        { turn: 1, input: 38100, output: 1620, cached: 24900, duration_ms: null },
        { turn: 2, input: 40500, output: 1940, cached: 33200, duration_ms: null },
        { turn: 3, input: 42100, output: 980, cached: 36800, duration_ms: null },
      ],
      stream: [
        { at: NOW_SEC - 3595, type: 'pack', summary: 'Jev + Laya verified 9/49 candidate files · 63.5% reduction.' },
        { at: NOW_SEC - 3180, type: 'done', summary: 'Completed with exit_code=0 · 42/42 unit tests passing.' },
      ],
    },
    {
      task_id: 'c1d45f88-9c31-4a77-b012-5e8b2203c303',
      display_status: 'done',
      status: 'done',
      platform: 'gemini',
      model: 'gemini-2.5-pro',
      root: '/workspace/atlas-engine',
      mode: 'turn-by-turn',
      pack_mode: 'filtered',
      force_gate: false,
      started_at: NOW_SEC - 14400,
      ended_at: NOW_SEC - 13720,
      exit_code: 0,
      output: '/workspace/atlas-engine/.gate-out/pack-c1d45f88.json',
      request: 'Optimize spatial hash bucket lookup and eliminate per-frame Float32Array allocations.',
      estimates: { before: 216400, after: 78100, pct: 63.9, cost_usd: 0.28 },
      turns: [
        { turn: 1, input: 52000, output: 2310, cached: 36200, duration_ms: 4120 },
        { turn: 2, input: 54200, output: 1760, cached: 45100, duration_ms: 3640 },
      ],
      stream: [
        { at: NOW_SEC - 14390, type: 'pack', summary: 'Selected 14/82 files (63.9% reduction).' },
        { at: NOW_SEC - 13720, type: 'done', summary: 'Frame time dropped from 14.2ms to 3.8ms on 10k entities.' },
      ],
    },
    {
      task_id: 'd7e89a44-2f10-4b33-a801-9c1f1104d404',
      display_status: 'done',
      status: 'done',
      platform: 'claude',
      model: 'claude-opus-4-5',
      root: '/workspace/pulse-ui',
      mode: 'reuse-pack',
      pack_mode: 'filtered',
      force_gate: false,
      started_at: NOW_SEC - 42000,
      ended_at: NOW_SEC - 41100,
      exit_code: 0,
      output: '/workspace/pulse-ui/.gate-out/pack-d7e89a44.json',
      request: 'Audit keyboard focus ring & prefers-reduced-motion compliance across dialog and segmented controls.',
      estimates: { before: 126000, after: 49200, pct: 61.0, cost_usd: 0.89 },
      turns: [
        { turn: 1, input: 49200, output: 2450, cached: 38900, duration_ms: 6280 },
      ],
      stream: [
        { at: NOW_SEC - 41100, type: 'done', summary: 'All 18 accessibility assertions green.' },
      ],
    },
    {
      task_id: 'e3a12b77-6d44-4e55-9123-4b7c3305e505',
      display_status: 'done',
      status: 'done',
      platform: 'deepseek',
      model: 'deepseek-reasoner',
      root: '/workspace/nova-api',
      mode: 'turn-by-turn',
      pack_mode: 'bypass_small',
      force_gate: false,
      started_at: NOW_SEC - 96000,
      ended_at: NOW_SEC - 95400,
      exit_code: 0,
      output: '/workspace/nova-api/.gate-out/pack-e3a12b77.json',
      request: 'Verify OpenAPI schema compatibility for webhook v2 payload fields.',
      estimates: { before: 34200, after: 34200, pct: 0, cost_usd: 0.04 },
      turns: [
        { turn: 1, input: 34200, output: 1120, cached: 21000, duration_ms: 3450 },
      ],
      stream: [
        { at: NOW_SEC - 95400, type: 'done', summary: 'Small workspace (<50K tokens) sent directly without unnecessary filtering.' },
      ],
    },
    {
      task_id: 'f9b01c66-1e99-4a12-8f44-2d8e4406f606',
      display_status: 'failed',
      status: 'failed',
      platform: 'codex',
      model: 'gpt-5.2-codex',
      root: '/workspace/orbit-docs',
      mode: 'initial-only',
      pack_mode: 'filtered',
      force_gate: true,
      started_at: NOW_SEC - 172800,
      ended_at: NOW_SEC - 172400,
      exit_code: 2,
      error: 'Simulated demo warning: target branch had unstaged conflict in docs/changelog.md',
      output: '/workspace/orbit-docs/.gate-out/pack-f9b01c66.json',
      request: 'Generate v2.4 changelog summary from release tags.',
      estimates: { before: 91500, after: 41200, pct: 55.0, cost_usd: 0.12 },
      turns: [
        { turn: 1, input: 41200, output: 640, cached: 25100, duration_ms: null },
      ],
      stream: [
        { at: NOW_SEC - 172400, type: 'error', summary: 'Aborted safely before modifying working tree.' },
      ],
    },
  ];

  const SAFE_LOGS = {
    service: [
      isoAt(NOW_SEC - 1800) + ' [INFO] context-gate console ready (demo static mode)',
      isoAt(NOW_SEC - 920) + ' [INFO] prewarmed 24 period x platform snapshots in 11.4ms',
      isoAt(NOW_SEC - 420) + ' [INFO] gate_proxy task a4f91c20 pack ready (66.1% reduction)',
      isoAt(NOW_SEC - 120) + ' [INFO] memory nebula graph synced (32 nodes, 6 clusters, 58 links)',
    ].join('\n'),
    metrics: [
      JSON.stringify({ at: NOW_SEC - 900, event: 'pack', project: 'Acme Studio', reduction_pct: 66.1, latency_ms: 142 }),
      JSON.stringify({ at: NOW_SEC - 300, event: 'bundle_hit', snapshots: 24, version: 'demo-v1' }),
    ].join('\n'),
  };

  function computeStats(period, platform, day, model) {
    const mode = state.costMode;
    const effPeriod = ['all', 'today', 'week', 'month'].includes(period) ? period : 'all';
    const effPlatform = platform || 'all';
    const since =
      effPeriod === 'today' ? TODAY_MIDNIGHT
      : effPeriod === 'week' ? NOW_SEC - 7 * 86400
      : effPeriod === 'month' ? NOW_SEC - 30 * 86400
      : 0;

    let dayStart = null;
    let dayEnd = null;
    if (day) {
      if (/^\d{4}-\d{2}$/.test(day)) {
        const y = Number(day.slice(0, 4));
        const m = Number(day.slice(5, 7)) - 1;
        dayStart = Math.floor(new Date(y, m, 1).getTime() / 1000);
        dayEnd = Math.floor(new Date(y, m + 1, 1).getTime() / 1000);
      } else if (/^\d{4}-\d{2}-\d{2}$/.test(day)) {
        const y = Number(day.slice(0, 4));
        const m = Number(day.slice(5, 7)) - 1;
        const dd = Number(day.slice(8, 10));
        dayStart = Math.floor(new Date(y, m, dd).getTime() / 1000);
        dayEnd = Math.floor(new Date(y, m, dd + 1).getTime() / 1000);
      }
    }

    // 1. Series (pre-period, filtered by platform & optional day)
    const seriesMap = new Map();
    const dayRecentList = [];
    let dayTotal = 0;

    for (let i = 0; i < ALL_TURNS.length; i++) {
      const t = ALL_TURNS[i];
      if (effPlatform !== 'all' && t.platform !== effPlatform) continue;
      if (dayStart !== null && (t.at < dayStart || t.at >= dayEnd)) continue;

      const c = calcTurnCost(t, mode);
      const dk = dayKey(t.at);
      let b = seriesMap.get(dk);
      if (!b) {
        b = { tokens: 0, cost: 0, cached: 0, input: 0 };
        seriesMap.set(dk, b);
      }
      b.tokens += t.actual_input + t.actual_output;
      b.cost += c.costActual;
      b.input += t.actual_input;
      b.cached += t.cached;

      if (dayStart !== null) {
        dayTotal += 1;
        if (dayRecentList.length < 300) dayRecentList.push(serializeTurn(t, mode));
      }
    }

    const series = Array.from(seriesMap.entries())
      .sort((a, b) => a[0].localeCompare(b[0]))
      .map(([d, b]) => ({
        day: d,
        tokens: b.tokens,
        cost: roundTo(b.cost, 4),
        cached: b.cached,
        input: b.input,
        hitrate: b.input > 0 ? roundTo((100 * b.cached) / b.input, 2) : null,
      }));

    // 2. Aggregations (filtered by period + platform + day + optional model)
    const totalAgg = makeAgg();
    const platAggs = new Map();
    const modelAggs = new Map();
    const recent = [];

    for (let i = 0; i < ALL_TURNS.length; i++) {
      const t = ALL_TURNS[i];
      if (effPlatform !== 'all' && t.platform !== effPlatform) continue;
      if (since && t.at < since) continue;
      if (dayStart !== null && (t.at < dayStart || t.at >= dayEnd)) continue;

      const c = calcTurnCost(t, mode);

      // Platform totals are pre-model filter (same as console_data.py)
      let pa = platAggs.get(t.platform);
      if (!pa) {
        pa = makeAgg();
        platAggs.set(t.platform, pa);
      }
      addTurnToAgg(pa, t, c);

      if (model && t.model !== model) continue;

      addTurnToAgg(totalAgg, t, c);

      const mKey = t.platform + '|' + t.model;
      let ma = modelAggs.get(mKey);
      if (!ma) {
        ma = {
          platform: t.platform,
          model: t.model,
          agg: makeAgg(),
          allFree: true,
          sources: new Set(),
          originalModels: new Set(),
        };
        modelAggs.set(mKey, ma);
      }
      addTurnToAgg(ma.agg, t, c);
      if (!c.isFree) ma.allFree = false;
      ma.sources.add(t.source);
      ma.originalModels.add(t.original_model);

      if (recent.length < (model ? 500 : 120)) {
        recent.push(serializeTurn(t, mode));
      }
    }

    // Scale A/B benchmarks proportionally to period so today/week/month feel natural
    const abScale = effPeriod === 'today' ? 0.14 : effPeriod === 'week' ? 0.38 : effPeriod === 'month' ? 0.68 : 1.0;
    const abByPlat = new Map();
    let abBefore = 0;
    let abAfter = 0;
    let abPairs = 0;
    for (const ab of AB_BENCHMARKS) {
      if (effPlatform !== 'all' && ab.platform !== effPlatform) continue;
      const bIn = Math.round(ab.baseline_input * abScale);
      const fIn = Math.round(ab.filtered_input * abScale);
      const pairs = Math.max(1, Math.round(ab.pairs * abScale));
      abByPlat.set(ab.platform, { saved: bIn - fIn, base: bIn, pairs });
      abBefore += bIn;
      abAfter += fIn;
      abPairs += pairs;
    }

    const by_platform = Array.from(platAggs.entries())
      .sort((a, b) => PLAT_ORDER.indexOf(a[0]) - PLAT_ORDER.indexOf(b[0]))
      .map(([name, pa]) => {
        const fin = finalizeAgg(pa);
        const ab = abByPlat.get(name);
        const avgInpPrice = fin.input_tokens > 0 ? fin.cost_actual_usd / fin.input_tokens : 0;
        return {
          platform: name,
          ...fin,
          ab_saved_tokens: ab ? ab.saved : 0,
          ab_pairs: ab ? ab.pairs : 0,
          ab_reduction_pct: ab && ab.base ? roundTo((100 * ab.saved) / ab.base, 2) : null,
          ab_saved_usd: ab ? roundTo(ab.saved * avgInpPrice, 4) : null,
        };
      });

    const by_model = Array.from(modelAggs.values())
      .sort((a, b) => b.agg.cost_actual - a.agg.cost_actual || b.agg.requests - a.agg.requests)
      .map(ma => {
        const fin = finalizeAgg(ma.agg);
        return {
          platform: ma.platform,
          model: ma.model,
          requests: fin.requests,
          measured_requests: fin.measured_requests,
          before_est: fin.estimated_before,
          after_est: fin.estimated_after,
          actual_input: fin.input_tokens,
          actual_output: fin.output_tokens,
          cached: fin.cached_tokens,
          uncached_input: fin.uncached_input_tokens,
          cache_write: fin.cache_write_tokens,
          cache_tokens: fin.cache_tokens,
          cache_hit_pct: fin.cache_hit_pct,
          saved_estimated: fin.estimated_saved,
          cost_before_usd: fin.cost_before_usd,
          cost_after_est_usd: fin.cost_after_est_usd,
          cost_actual_usd: fin.cost_actual_usd,
          cost_without_cache_usd: fin.cost_without_cache_usd,
          cache_saved_usd: fin.cache_saved_usd,
          cache_cost_saved_pct: fin.cache_cost_saved_pct,
          unpriced_requests: 0,
          unpriced_tokens: 0,
          free_tokens: fin.free_tokens,
          free_requests: fin.free_requests,
          local_router_tokens: fin.local_router_tokens,
          local_router_requests: fin.local_router_requests,
          speed_samples: fin.speed_samples,
          tps_avg: fin.tps_avg,
          tps_median: fin.tps_median,
          tps_p10: fin.tps_p10,
          tps_p90: fin.tps_p90,
          priced: true,
          free: ma.allFree,
          price_sources: [mode === 'official' ? 'official_list' : 'demo_configured'],
          sources: Array.from(ma.sources),
          original_models: Array.from(ma.originalModels),
        };
      });

    const isLight = Boolean(model || day);
    return {
      updated_at: Math.floor(Date.now() / 1000),
      service: 'online',
      state_dir: '/workspace/.context-gate-demo',
      period: effPeriod,
      platform: effPlatform,
      platforms: PLAT_ORDER.slice(),
      cost_mode: mode,
      summary: finalizeAgg(totalAgg),
      by_platform,
      by_model,
      unpriced_models: [],
      prices_file: '/workspace/.context-gate-demo/prices.json',
      recent,
      day_recent: dayStart !== null ? dayRecentList : null,
      day_total: dayStart !== null ? dayTotal : null,
      series,
      workbench: isLight ? null : WORKBENCH_ROWS,
      workbench_error: null,
      audit: isLight ? null : AUDIT_ROWS,
      gate_tasks: isLight ? null : GATE_TASKS,
      global_ab: {
        pairs: abPairs,
        before: abBefore,
        after: abAfter,
        saved: abBefore - abAfter,
        reduction_pct: abBefore ? roundTo((100 * (abBefore - abAfter)) / abBefore, 2) : null,
      },
      logs: SAFE_LOGS,
      _demo_gap_month: GAP_MONTH_KEY,
    };
  }

  function computeStatsBundle(periodsParam, platformsParam) {
    const periods = periodsParam ? periodsParam.split(',').filter(Boolean) : ['all', 'today', 'week', 'month'];
    const plats = platformsParam ? platformsParam.split(',').filter(Boolean) : ['all', ...PLAT_ORDER];
    const sharedKeys = ['updated_at', 'service', 'state_dir', 'platforms', 'cost_mode', 'prices_file', 'workbench', 'workbench_error', 'audit', 'gate_tasks', 'logs'];
    const base = computeStats('all', 'all', null, null);
    const shared = {};
    sharedKeys.forEach(k => { shared[k] = base[k]; });
    const items = {};
    for (const p of periods) {
      for (const pl of plats) {
        const snap = (p === 'all' && pl === 'all') ? base : computeStats(p, pl, null, null);
        const slim = {};
        for (const k of Object.keys(snap)) {
          if (!sharedKeys.includes(k)) slim[k] = snap[k];
        }
        items[p + '|' + pl] = slim;
      }
    }
    return {
      version: 'demo-v' + state.statsVersion + '-' + state.costMode,
      cost_mode: state.costMode,
      periods,
      platforms: plats,
      shared,
      items,
    };
  }

  // =========================================================================
  // 2. SUBSCRIPTION QUOTA MOCK DATA
  // =========================================================================
  const quotaState = {
    codex: {
      status: 'ok',
      linked: true,
      unlinked_reason: '',
      account: 'demo-pro@acme.example',
      checked_at: NOW_SEC - 45,
      updated_at: NOW_SEC - 45,
      next_at: NOW_SEC + 255,
      refreshing: false,
      error: '',
      settings: { enabled: true, interval: 300, five_hour_threshold: 10, weekly_threshold: 10, notify: true, stop_all: false, resume_paused: false },
      alerts: [],
      protection: { status: 'idle', paused_count: 0, resumed_count: 0, attention_count: 0, blocked_by: [] },
      windows: [
        { window: 'five_hour', label: '5 小时额度', remaining: 78.4, used_pct: 21.6, resets_at: NOW_SEC + 9840, usage: { tokens: 1842000, cost: 4.18 } },
        { window: 'weekly', label: '每周额度', remaining: 64.2, used_pct: 35.8, resets_at: NOW_SEC + 345600, usage: { tokens: 9640000, cost: 21.90 } },
      ],
    },
    claude: {
      status: 'ok',
      linked: true,
      unlinked_reason: '',
      account: 'studio-team@acme.example',
      checked_at: NOW_SEC - 38,
      updated_at: NOW_SEC - 38,
      next_at: NOW_SEC + 262,
      refreshing: false,
      error: '',
      settings: { enabled: true, interval: 300, five_hour_threshold: 10, weekly_threshold: 10, notify: true, stop_all: true, resume_paused: true },
      alerts: [],
      protection: { status: 'idle', paused_count: 0, resumed_count: 2, attention_count: 0, blocked_by: [] },
      windows: [
        { window: 'five_hour', label: '5 小时额度', remaining: 24.5, used_pct: 75.5, resets_at: NOW_SEC + 5420, usage: { tokens: 3420000, cost: 11.45 } },
        { window: 'weekly', label: '每周额度', remaining: 58.0, used_pct: 42.0, resets_at: NOW_SEC + 288000, usage: { tokens: 16850000, cost: 48.20 } },
      ],
    },
    'agy-a': {
      status: 'ok',
      linked: true,
      unlinked_reason: '',
      account: 'atlas-ci@nova.example',
      checked_at: NOW_SEC - 62,
      updated_at: NOW_SEC - 62,
      next_at: NOW_SEC + 238,
      refreshing: false,
      error: '',
      settings: { enabled: true, interval: 300, five_hour_threshold: 10, weekly_threshold: 10, notify: false, stop_all: false, resume_paused: false },
      alerts: ['five_hour'],
      protection: { status: 'idle', paused_count: 0, resumed_count: 0, attention_count: 0, blocked_by: [] },
      windows: [
        { window: 'five_hour', label: '5 小时额度', remaining: 8.5, used_pct: 91.5, resets_at: NOW_SEC + 2940, usage: { tokens: 2950000, cost: 5.12 } },
        { window: 'weekly', label: '每周额度', remaining: 71.0, used_pct: 29.0, resets_at: NOW_SEC + 412000, usage: { tokens: 8140000, cost: 14.30 } },
      ],
    },
    devin: {
      status: 'ok',
      linked: true,
      unlinked_reason: '',
      account: 'ops-bot@acme.example',
      checked_at: NOW_SEC - 80,
      updated_at: NOW_SEC - 80,
      next_at: NOW_SEC + 220,
      refreshing: false,
      error: '',
      settings: { enabled: true, interval: 300, five_hour_threshold: 10, weekly_threshold: 10, notify: false, stop_all: false, resume_paused: false },
      alerts: [],
      protection: { status: 'idle', paused_count: 0, resumed_count: 0, attention_count: 0, blocked_by: [] },
      windows: [
        { window: 'five_hour', label: '5 小时额度', remaining: 86.0, used_pct: 14.0, resets_at: NOW_SEC + 12400, usage: { tokens: 620000, cost: 1.85 } },
        { window: 'weekly', label: '每周额度', remaining: 79.5, used_pct: 20.5, resets_at: NOW_SEC + 390000, usage: { tokens: 3240000, cost: 8.90 } },
      ],
    },
    kiro: {
      status: 'ok',
      linked: true,
      unlinked_reason: '',
      account: 'builder@atlas.example',
      checked_at: NOW_SEC - 95,
      updated_at: NOW_SEC - 95,
      next_at: NOW_SEC + 205,
      refreshing: false,
      error: '',
      settings: { enabled: true, interval: 300, five_hour_threshold: 10, weekly_threshold: 10, notify: false, stop_all: false, resume_paused: false },
      alerts: [],
      protection: { status: 'idle', paused_count: 0, resumed_count: 0, attention_count: 0, blocked_by: [] },
      windows: [
        { window: 'monthly', label: '月度基础额度', remaining: 84.2, used_pct: 15.8, resets_at: NOW_SEC + 1209600, usage: { tokens: 1940000, cost: 0 } },
      ],
    },
  };

  function getQuotaSnapshot() {
    return {
      platforms: JSON.parse(JSON.stringify(quotaState)),
      intervals: [5, 15, 30, 60, 180, 300, 600, 1800],
      usage_sync: {
        last_started: NOW_SEC - 48,
        last_completed: NOW_SEC - 42,
        next_due: NOW_SEC + 258,
        error: '',
      },
    };
  }

  function getQuotaUsage(params) {
    const plat = params.get('platform') || 'codex';
    const tier = params.get('tier') || '5h';
    const account = params.get('account') || 'all';
    const detail = params.get('detail') === '1' || params.get('detail') === 'true';
    const pState = quotaState[plat] || quotaState.codex;
    const acctName = pState.account || 'demo-pro@acme.example';
    const step = tier === 'week' ? 7 * 86400 : 5 * 3600;
    const count = tier === 'week' ? 4 : 6;
    const windows = [];
    for (let i = 0; i < count; i++) {
      const end = NOW_SEC - i * step;
      const start = end - step;
      const pct = roundTo(18 + ((i * 17 + plat.length * 9) % 58), 1);
      const tok = Math.round((tier === 'week' ? 4200000 : 720000) * (0.65 + ((i * 13) % 10) * 0.08));
      const cost = roundTo((tok / 1e6) * (plat === 'claude' ? 3.2 : 2.1), 2);
      windows.push({
        start,
        end,
        window_basis: 'account_snapshot',
        percent: account === 'all' ? null : pct,
        percent_reason: account === 'all' ? 'multiple_accounts' : null,
        tokens: tok,
        cost,
        models: [
          {
            model: plat === 'claude' ? 'claude-sonnet-4-5' : 'gpt-5.3-codex',
            requests: 12 + i * 3,
            input: Math.round(tok * 0.88),
            output: Math.round(tok * 0.12),
            cache_read: Math.round(tok * 0.64),
            cache_creation: Math.round(tok * 0.08),
            cost: roundTo(cost * 0.76, 2),
          },
          {
            model: plat === 'claude' ? 'claude-haiku-4-5' : 'gpt-5.2-codex',
            requests: 6 + i,
            input: Math.round(tok * 0.10),
            output: Math.round(tok * 0.02),
            cache_read: Math.round(tok * 0.06),
            cache_creation: Math.round(tok * 0.01),
            cost: roundTo(cost * 0.24, 2),
          },
        ],
      });
    }
    if (detail) {
      return {
        accounts: [acctName],
        anchored: true,
        models: windows[0].models,
      };
    }
    return {
      accounts: [acctName],
      anchored: true,
      windows,
    };
  }

  // =========================================================================
  // 3. MODEL ROUTER MOCK DATA
  // =========================================================================
  const routerProviders = [
    { id: 1, name: 'Anthropic Direct', baseUrl: 'https://api.anthropic.example/v1', note: 'Primary Claude coding & architecture pool', enabled: true, strategy: 'priority', keyCount: 2, enabledKeyCount: 2, pausedKeyCount: 0, quotaSupported: true, baseQuotaOnly: false },
    { id: 2, name: 'OpenAI Gateway', baseUrl: 'https://api.openai.example/v1', note: 'Codex & Responses API gateway', enabled: true, strategy: 'priority', keyCount: 2, enabledKeyCount: 2, pausedKeyCount: 0, quotaSupported: true, baseQuotaOnly: false },
    { id: 3, name: 'Google Vertex Studio', baseUrl: 'https://vertex.acme.example/v1', note: 'Gemini 2.5 Pro / Flash regional pool', enabled: true, strategy: 'priority', keyCount: 1, enabledKeyCount: 1, pausedKeyCount: 0, quotaSupported: true, baseQuotaOnly: false },
    { id: 4, name: 'DeepSeek Cloud', baseUrl: 'https://api.deepseek.example/v1', note: 'Off-peak reasoning & batch analysis', enabled: true, strategy: 'fixed', keyCount: 1, enabledKeyCount: 1, pausedKeyCount: 0, quotaSupported: true, baseQuotaOnly: false },
    { id: 5, name: 'Local Ollama Node', baseUrl: 'http://127.0.0.1:11434/v1', note: 'Zero-cost local Qwen3 / Llama 4 inference', enabled: true, strategy: 'fixed', keyCount: 1, enabledKeyCount: 1, pausedKeyCount: 0, quotaSupported: false, baseQuotaOnly: false },
  ];

  const routerModels = [
    { id: 101, modelId: 'claude-sonnet-4-5', displayName: 'Claude Sonnet 4.5', providerId: 1, providerName: 'Anthropic Direct', upstreamModel: 'claude-sonnet-4-5-20260929', enabled: true, providerEnabled: true },
    { id: 102, modelId: 'claude-opus-4-5', displayName: 'Claude Opus 4.5', providerId: 1, providerName: 'Anthropic Direct', upstreamModel: 'claude-opus-4-5-20261014', enabled: true, providerEnabled: true },
    { id: 103, modelId: 'gpt-5.3-codex', displayName: 'GPT-5.3 Codex', providerId: 2, providerName: 'OpenAI Gateway', upstreamModel: 'gpt-5.3-codex', enabled: true, providerEnabled: true },
    { id: 104, modelId: 'gemini-2.5-pro', displayName: 'Gemini 2.5 Pro', providerId: 3, providerName: 'Google Vertex Studio', upstreamModel: 'gemini-2.5-pro', enabled: true, providerEnabled: true },
    { id: 105, modelId: 'gemini-2.5-flash', displayName: 'Gemini 2.5 Flash', providerId: 3, providerName: 'Google Vertex Studio', upstreamModel: 'gemini-2.5-flash', enabled: true, providerEnabled: true },
    { id: 106, modelId: 'deepseek-reasoner', displayName: 'DeepSeek Reasoner', providerId: 4, providerName: 'DeepSeek Cloud', upstreamModel: 'deepseek-reasoner', enabled: true, providerEnabled: true },
    { id: 107, modelId: 'qwen3-coder-32b', displayName: 'Qwen3 Coder 32B (Local)', providerId: 5, providerName: 'Local Ollama Node', upstreamModel: 'qwen3-coder:32b', enabled: true, providerEnabled: true },
    { id: 108, modelId: 'llama-4-scout:free', displayName: 'Llama 4 Scout (Free)', providerId: 5, providerName: 'Local Ollama Node', upstreamModel: 'llama4-scout:latest', enabled: true, providerEnabled: true },
  ];

  const routerAliases = [
    { aliasId: 'smart-default', targets: ['claude-sonnet-4-5', 'gpt-5.3-codex', 'gemini-2.5-pro'] },
    { aliasId: 'fast-edit', targets: ['gemini-2.5-flash', 'qwen3-coder-32b'] },
    { aliasId: 'deep-reason', targets: ['claude-opus-4-5', 'deepseek-reasoner'] },
    { aliasId: 'local-free', targets: ['qwen3-coder-32b', 'llama-4-scout:free'] },
  ];

  let routerLogs = [
    { id: 'rl-01', ts: (NOW_SEC - 140) * 1000, endpoint: '/v1/messages', isStream: true, requestedModel: 'smart-default', resolvedModel: 'claude-sonnet-4-5', providerName: 'Anthropic Direct', statusCode: 200, latencyMs: 612, inputTokens: 34200, outputTokens: 1480, totalTokens: 35680, error: '' },
    { id: 'rl-02', ts: (NOW_SEC - 520) * 1000, endpoint: '/v1/responses', isStream: true, requestedModel: 'gpt-5.3-codex', resolvedModel: 'gpt-5.3-codex', providerName: 'OpenAI Gateway', statusCode: 200, latencyMs: 488, inputTokens: 28900, outputTokens: 1120, totalTokens: 30020, error: '' },
    { id: 'rl-03', ts: (NOW_SEC - 1290) * 1000, endpoint: '/v1/chat/completions', isStream: true, requestedModel: 'fast-edit', resolvedModel: 'gemini-2.5-flash', providerName: 'Google Vertex Studio', statusCode: 200, latencyMs: 284, inputTokens: 19400, outputTokens: 940, totalTokens: 20340, error: '' },
    { id: 'rl-04', ts: (NOW_SEC - 2450) * 1000, endpoint: '/v1/chat/completions', isStream: true, requestedModel: 'local-free', resolvedModel: 'qwen3-coder-32b', providerName: 'Local Ollama Node', statusCode: 200, latencyMs: 196, inputTokens: 14800, outputTokens: 860, totalTokens: 15660, error: '' },
    { id: 'rl-05', ts: (NOW_SEC - 4800) * 1000, endpoint: '/v1/chat/completions', isStream: false, requestedModel: 'deep-reason', resolvedModel: 'deepseek-reasoner', providerName: 'DeepSeek Cloud', statusCode: 200, latencyMs: 1140, inputTokens: 22100, outputTokens: 2150, totalTokens: 24250, error: '' },
  ];

  function getRouterSnapshot(period, provider) {
    const scale = period === 'today' ? 0.14 : period === 'week' ? 0.42 : period === 'month' ? 0.74 : 1.0;
    const byProvAll = [
      { provider: 'Anthropic Direct', requests: Math.round(418 * scale), tokens: Math.round(18420000 * scale), measuredRequests: Math.round(418 * scale), errors: Math.max(0, Math.round(4 * scale)), avgLatencyMs: 615 },
      { provider: 'OpenAI Gateway', requests: Math.round(312 * scale), tokens: Math.round(13240000 * scale), measuredRequests: Math.round(312 * scale), errors: Math.max(0, Math.round(3 * scale)), avgLatencyMs: 520 },
      { provider: 'Google Vertex Studio', requests: Math.round(246 * scale), tokens: Math.round(10890000 * scale), measuredRequests: Math.round(246 * scale), errors: Math.max(0, Math.round(2 * scale)), avgLatencyMs: 342 },
      { provider: 'DeepSeek Cloud', requests: Math.round(164 * scale), tokens: Math.round(5920000 * scale), measuredRequests: Math.round(164 * scale), errors: Math.max(0, Math.round(2 * scale)), avgLatencyMs: 890 },
      { provider: 'Local Ollama Node', requests: Math.round(198 * scale), tokens: Math.round(4680000 * scale), measuredRequests: Math.round(198 * scale), errors: 0, avgLatencyMs: 214 },
    ];
    const byProvider = provider && provider !== 'all' ? byProvAll.filter(x => x.provider === provider) : byProvAll;
    const byModelAll = [
      { model: 'claude-sonnet-4-5', provider: 'Anthropic Direct', requests: Math.round(284 * scale), inputTokens: Math.round(11800000 * scale), outputTokens: Math.round(780000 * scale), measuredRequests: Math.round(284 * scale), errors: Math.max(0, Math.round(2 * scale)) },
      { model: 'gpt-5.3-codex', provider: 'OpenAI Gateway', requests: Math.round(312 * scale), inputTokens: Math.round(12400000 * scale), outputTokens: Math.round(840000 * scale), measuredRequests: Math.round(312 * scale), errors: Math.max(0, Math.round(3 * scale)) },
      { model: 'gemini-2.5-pro', provider: 'Google Vertex Studio', requests: Math.round(132 * scale), inputTokens: Math.round(6200000 * scale), outputTokens: Math.round(490000 * scale), measuredRequests: Math.round(132 * scale), errors: Math.max(0, Math.round(1 * scale)) },
      { model: 'gemini-2.5-flash', provider: 'Google Vertex Studio', requests: Math.round(114 * scale), inputTokens: Math.round(3900000 * scale), outputTokens: Math.round(300000 * scale), measuredRequests: Math.round(114 * scale), errors: Math.max(0, Math.round(1 * scale)) },
      { model: 'qwen3-coder-32b', provider: 'Local Ollama Node', requests: Math.round(198 * scale), inputTokens: Math.round(4320000 * scale), outputTokens: Math.round(360000 * scale), measuredRequests: Math.round(198 * scale), errors: 0 },
      { model: 'deepseek-reasoner', provider: 'DeepSeek Cloud', requests: Math.round(164 * scale), inputTokens: Math.round(5420000 * scale), outputTokens: Math.round(500000 * scale), measuredRequests: Math.round(164 * scale), errors: Math.max(0, Math.round(2 * scale)) },
    ];
    const byModel = provider && provider !== 'all' ? byModelAll.filter(x => x.provider === provider) : byModelAll;
    const reqs = byProvider.reduce((s, x) => s + x.requests, 0);
    const errs = byProvider.reduce((s, x) => s + x.errors, 0);
    const inp = byModel.reduce((s, x) => s + x.inputTokens, 0);
    const out = byModel.reduce((s, x) => s + x.outputTokens, 0);
    const avgLat = byProvider.length ? Math.round(byProvider.reduce((s, x) => s + x.avgLatencyMs, 0) / byProvider.length) : 0;
    return {
      connected: true,
      serverRunning: true,
      providers: routerProviders,
      models: routerModels,
      aliases: routerAliases,
      logs: routerLogs,
      settings: state.routerSettings,
      info: {
        version: '2.4.0-demo',
        endpoint: 'http://127.0.0.1:' + state.routerSettings.port + '/v1',
        providers: routerProviders.map(p => p.name),
      },
      dashboard: {
        activeProviders: routerProviders.filter(p => p.enabled).length,
        activeModels: routerModels.filter(m => m.enabled).length,
        totals: {
          requests: reqs,
          measuredRequests: reqs,
          errors: errs,
          inputTokens: inp,
          outputTokens: out,
          totalTokens: inp + out,
          avgLatencyMs: avgLat,
        },
        usage: {
          byProvider,
          byModel,
        },
      },
    };
  }

  function getRouterQuotasReport(includeDisabled) {
    const providers = [
      {
        providerId: 1, providerName: 'Anthropic Direct', quotaKind: 'balance', unit: 'USD',
        availableTotal: 248.85, extraFreeTotal: 0, checkedKeys: 2, usableCount: 2,
        keys: [
          { keyId: 11, label: 'Primary Workspace Key', masked: 'demo-ant-••••-7a21', enabled: true, status: 'ok', available: 184.50, unit: 'USD', latencyMs: 142 },
          { keyId: 12, label: 'Failover CI Key', masked: 'demo-ant-••••-9c04', enabled: true, status: 'ok', available: 64.35, unit: 'USD', latencyMs: 168 },
        ],
      },
      {
        providerId: 2, providerName: 'OpenAI Gateway', quotaKind: 'balance', unit: 'USD',
        availableTotal: 312.40, extraFreeTotal: 0, checkedKeys: 2, usableCount: 2,
        keys: [
          { keyId: 21, label: 'Codex Pro Key', masked: 'demo-oai-••••-3f18', enabled: true, status: 'ok', available: 220.00, unit: 'USD', latencyMs: 128 },
          { keyId: 22, label: 'Backup Key', masked: 'demo-oai-••••-5e90', enabled: true, status: 'ok', available: 92.40, unit: 'USD', latencyMs: 151 },
        ],
      },
      {
        providerId: 4, providerName: 'DeepSeek Cloud', quotaKind: 'balance', unit: 'USD',
        availableTotal: 46.20, extraFreeTotal: 10.0, checkedKeys: 1, usableCount: 1,
        keys: [
          { keyId: 41, label: 'Off-Peak Pool', masked: 'demo-dsk-••••-1d82', enabled: true, status: 'ok', available: 46.20, unit: 'USD', latencyMs: 194 },
        ],
      },
    ];
    return {
      checkedAt: Date.now(),
      fromCache: false,
      includeDisabled: !!includeDisabled,
      providers,
      unsupportedProviders: [{ providerId: 5, providerName: 'Local Ollama Node', reason: '本地部署无远程余额' }],
      totals: {
        usdAvailable: 607.45,
        usdBalance: 607.45,
        usdDaily: 0,
        kiroCredits: 0,
        quickAccounts: 0,
        extraFreeUsd: 10.0,
        extraBonusCredits: 0,
        supportedProviders: providers.length,
        unsupportedProviders: 1,
        checkedKeys: 5,
        usableKeys: 5,
      },
    };
  }

  function getRouterCapabilities() {
    const ts = Date.now() - 45000;
    const records = [
      { model: 'claude-sonnet-4-5', platform: 'Anthropic Direct', upstreamModel: 'claude-sonnet-4-5-20260929', enabled: true, status: 'available', toolCalls: 'supported', responsesApi: 'supported', price: { input: 3.0, output: 15.0, currency: 'USD' }, window: { p50Ms: 580, p95Ms: 1120, latencySamples: 284, errorRate: 0.007, failures: 2, requests: 284 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 410 }, lastError: null },
      { model: 'gpt-5.3-codex', platform: 'OpenAI Gateway', upstreamModel: 'gpt-5.3-codex', enabled: true, status: 'available', toolCalls: 'supported', responsesApi: 'supported', price: { input: 2.5, output: 20.0, currency: 'USD' }, window: { p50Ms: 490, p95Ms: 980, latencySamples: 312, errorRate: 0.009, failures: 3, requests: 312 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 365 }, lastError: null },
      { model: 'gemini-2.5-pro', platform: 'Google Vertex Studio', upstreamModel: 'gemini-2.5-pro', enabled: true, status: 'available', toolCalls: 'supported', responsesApi: 'supported', price: { input: 1.25, output: 10.0, currency: 'USD' }, window: { p50Ms: 420, p95Ms: 890, latencySamples: 132, errorRate: 0.008, failures: 1, requests: 132 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 312 }, lastError: null },
      { model: 'gemini-2.5-flash', platform: 'Google Vertex Studio', upstreamModel: 'gemini-2.5-flash', enabled: true, status: 'available', toolCalls: 'supported', responsesApi: 'supported', price: { input: 0.30, output: 2.5, currency: 'USD' }, window: { p50Ms: 240, p95Ms: 510, latencySamples: 114, errorRate: 0.009, failures: 1, requests: 114 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 188 }, lastError: null },
      { model: 'deepseek-reasoner', platform: 'DeepSeek Cloud', upstreamModel: 'deepseek-reasoner', enabled: true, status: 'degraded', toolCalls: 'supported', responsesApi: 'unknown', price: { input: 0.55, output: 2.19, currency: 'USD' }, window: { p50Ms: 940, p95Ms: 2480, latencySamples: 164, errorRate: 0.024, failures: 4, requests: 164 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 880 }, lastError: { kind: 'rate_limited', status: 429, message: 'Burst concurrency throttled (auto-retried)', at: ts - 180000, source: 'runtime' } },
      { model: 'qwen3-coder-32b', platform: 'Local Ollama Node', upstreamModel: 'qwen3-coder:32b', enabled: true, status: 'available', toolCalls: 'supported', responsesApi: 'supported', price: { input: 0, output: 0, currency: 'USD' }, window: { p50Ms: 190, p95Ms: 390, latencySamples: 198, errorRate: 0, failures: 0, requests: 198 }, probe: { lastAt: ts, kind: 'ok', latencyMs: 145 }, lastError: null },
    ];
    return {
      windowDays: 7,
      router: { reachable: true, url: 'http://127.0.0.1:18193' },
      counts: { available: 5, degraded: 1, timeout: 0, missing_key: 0, unavailable: 0, retired: 0, unknown: 0 },
      records,
    };
  }

  // =========================================================================
  // 4. SHARED MEMORY & MEMORY NEBULA (32 rich synthetic nodes, 6 clusters, 58 links)
  // =========================================================================
  const MEMORY_CLUSTERS = [
    { id: 'acme-studio', title: 'Acme Studio 渲染架构', path: 'projects/acme-studio.md' },
    { id: 'nova-api', title: 'Nova API 网关设计', path: 'projects/nova-api.md' },
    { id: 'atlas-engine', title: 'Atlas 空间引擎优化', path: 'projects/atlas-engine.md' },
    { id: 'pulse-ui', title: 'Pulse UI 设计系统', path: 'projects/pulse-ui.md' },
    { id: 'context-gate', title: 'Context Gate 压缩策略', path: 'system/context-gate.md' },
    { id: 'engineering', title: '工程与发布规范', path: 'standards/engineering.md' },
  ];

  const MEMORY_NODES_SPEC = [
    // Cluster 0: Acme Studio (6)
    ['mem-01', 'acme-studio', 'GPU 合成时间轴与离屏缓存', '将时间轴波形与关键帧图层分离到离屏 Canvas，缩放帧率稳定在 60fps，消除主线程回流。', 0.96, 0.98, 4, ['“波形渲染改为按轨道分块离屏烘焙后，缩放延迟从 19ms 降到 2.1ms。”']],
    ['mem-02', 'acme-studio', '光标锚点惯性缩放公式', '滚轮与触控板捏合统一按屏幕指针坐标反推世界锚点，采用帧率无关指数阻尼（1 - exp(-dt/tau)）。', 0.89, 0.95, 3, ['“120Hz ProMotion 与 60Hz 显示器保持完全一致的缩放惯性手感。”']],
    ['mem-03', 'acme-studio', 'WebCodecs 导出管线隔离', '视频帧编码迁入专用 Worker 并启用背压队列，防止大分辨率导出阻塞预览界面。', 0.84, 0.91, 2, ['“Worker 队列上限设为 6 帧，内存峰值下降 58%。”']],
    ['mem-04', 'acme-studio', '快捷键与和弦映射表', '支持单键工具切换与双键组合操作，并在输入框聚焦时自动挂起全局热键。', 0.72, 0.90, 2, ['“输入框内按下 J/K/L 不再误触播放控制。”']],
    ['mem-05', 'acme-studio', '工程快照原子写入策略', '项目 JSON 先写临时文件并 fsync 后 os.replace，避免异常退出导致工程文件半写损坏。', 0.81, 0.96, 3, ['“压测 500 次强退恢复，零损坏工程。”']],
    ['mem-06', 'acme-studio', '音频峰值分层金字塔', '按 64 / 512 / 4096 采样率预计算多级峰值数组，实现长音轨瞬时缩略显示。', 0.76, 0.92, 1, ['“90 分钟音轨首次展开耗时仅 14ms。”']],
    // Cluster 1: Nova API (6)
    ['mem-07', 'nova-api', '滑动窗口限流 Lua 脚本', '以 Redis 原子脚本实现毫秒级滑动窗口限流，p99 额外开销控制在 1.8ms 以内。', 0.94, 0.97, 5, ['“单节点 12k RPS 压测下限流误判率为 0。”']],
    ['mem-08', 'nova-api', '幂等键与 Webhook 指数退避', '所有写接口强制校验 Idempotency-Key，Webhook 失败按 2s/8s/32s/128s 退避并附带 HMAC 签名。', 0.91, 0.96, 3, ['“重复回调自动命中幂等缓存，避免重复入账。”']],
    ['mem-09', 'nova-api', '零停机 Schema 蓝绿迁移', '遵循 Expand → Backfill → Contract 三阶段规范，禁止在线上直接 DROP 非空列。', 0.85, 0.94, 2, ['“过去 14 次版本发布零锁表告警。”']],
    ['mem-10', 'nova-api', '下游连接池与主机级熔断', '为每个上游域名维护独立 Keep-Alive 连接池和 20s 短时熔断，避免单个慢上游拖垮全局。', 0.88, 0.95, 4, ['“故障上游触发熔断后，其他租户延迟无波动。”']],
    ['mem-11', 'nova-api', '结构化审计日志脱敏规则', '请求头与 Body 在落盘前统一剥离 Bearer Token、API Key 与 Cookie，保留追踪 TraceID。', 0.92, 0.99, 3, ['“正则扫描历史 100 万条日志确认零密钥泄露。”']],
    // Cluster 2: Atlas Engine (5)
    ['mem-12', 'atlas-engine', 'O(1) 整数打包空间哈希网格', '用 32 位位打包格点坐标替代字符串拼接键，万级实体命中查询无需堆内存分配。', 0.95, 0.97, 4, ['“500 次连续空间命中测试仅耗时 0.42ms。”']],
    ['mem-13', 'atlas-engine', '离屏发光精灵预烘焙复用', '将节点与粒子径向渐变预渲染到离屏画布，热路径仅调用 drawImage，杜绝每帧新建渐变对象。', 0.87, 0.95, 2, ['“GC 暂停次数从每秒 6 次降至 0 次。”']],
    ['mem-14', 'atlas-engine', '屏幕空间 AABB 标签碰撞避让', '按节点权重降序放置标注，自动跳过与高优先级标签重叠的候选位置，画面始终清爽。', 0.83, 0.93, 2, ['“千节点密集群聚视图标签重叠率 0%。”']],
    ['mem-15', 'atlas-engine', '视锥裁剪与背景边合批绘制', '将远景背景边按 3 档权重分桶合批，每帧最多执行 3 次 stroke()，大幅降低 Draw Call。', 0.86, 0.94, 3, ['“2,400 条连线仍保持 60fps 流畅拖拽。”']],
    ['mem-16', 'atlas-engine', '闲置自动停帧节能机制', '当阻尼速度与焦点差值收敛至阈值以下时自动停止 rAF 循环，CPU 占用回落至 0%。', 0.79, 0.96, 2, ['“静止浏览 2 秒后帧循环自动休眠。”']],
    // Cluster 3: Pulse UI (5)
    ['mem-17', 'pulse-ui', '三套主题语义令牌体系', '黑曜棱镜（Prism）、经典纸感（Original）与瑞士极简（Mono）共享语义变量并独立调校对比度。', 0.93, 0.98, 5, ['“SURFACE_CSS 始终保持最后一个 style 块，确保表面层级不被覆盖。”']],
    ['mem-18', 'pulse-ui', '双层近场鼠标聚光灯架构', '核心层 ::before 用 1px 遮罩边框光弧，表层 ::after 提供极净低饱和微光，相邻卡片缝隙联动点亮。', 0.90, 0.96, 3, ['“单全局 rAF 读写分离节流，Safari 与 Chrome 表现一致。”']],
    ['mem-19', 'pulse-ui', '共享元素弹性物理滑块', '主导航与分段控件采用 GPU translate3d/scale3d 弹性过渡，切页过程 400ms 动画保护防抢跑。', 0.88, 0.95, 4, ['“分支展开与收起全程平滑，无瞬移闪烁。”']],
    ['mem-20', 'pulse-ui', '完整降动效无障碍适配', '遵循 prefers-reduced-motion: reduce，自动关闭脉冲、惯性与位移过渡并保留瞬时清晰状态。', 0.82, 0.97, 2, ['“系统开启减弱动态效果后，所有交互即时吸附。”']],
    ['mem-21', 'pulse-ui', '等宽数字与防孤字 KPI 排版', '全站指标启用 tabular-nums 与原子化 .kpi-seg 单元，数字滚动与缩放过程绝不跳宽或孤字换行。', 0.84, 0.95, 2, ['“4 张 Hero KPI 卡片基线与分隔线完全水平对齐。”']],
    // Cluster 4: Context Gate (6)
    ['mem-22', 'context-gate', '核心记忆标记原样保留红线', '[CORE_MEMORY_START] 至 [CORE_MEMORY_END] 区间严禁检索器或审核器改写，确保关键架构约束不丢失。', 0.98, 0.99, 6, ['“每次打包前做逐字校验，核心约束 100% 透传。”']],
    ['mem-23', 'context-gate', 'Fritsch-Carlson 保单调三次样条', '趋势图曲线严格保单调绝不超调出负值或超过 100%，无输入空档月断线并用轻虚线桥接而非跌落 0%。', 0.92, 0.98, 3, ['“逐段 50 点插值验证零超调，真 0% 与空档月语义清晰区分。”']],
    ['mem-24', 'context-gate', '首屏 Bundle 预热瞬切架构', '控制台首屏后单次拉取 /v1/stats_bundle 填充全部周期与平台缓存，切换筛选零网络延迟。', 0.91, 0.96, 4, ['“125k 行账本下切平台响应 < 5ms。”']],
    ['mem-25', 'context-gate', '双口径计费：付费设置 vs 官方标价', '同一快照内所有金额严格统一计价口径，免费模型单独归堆，缺价模型如实计 tokens 不编造价格。', 0.89, 0.97, 3, ['“切换计价模式立即清空客户端缓存并全页重算。”']],
    ['mem-26', 'context-gate', '同任务 A/B 实测节省口径', '压缩节省只累计同任务 Full vs Gate 且答案正确的实测对照，无对照平台如实标示不虚报。', 0.86, 0.98, 2, ['“估算归估算、实测归实测，账本与 UI 保持完全诚实。”']],
    ['mem-27', 'context-gate', '只追加 SHA-256 哈希链证据', '任务结束自动记录 evidence.jsonl（seq + prev_hash + hash），尾部截断或单条篡改可被立即发现。', 0.85, 0.97, 2, ['“evidence.py verify 校验全链通过。”']],
    // Cluster 5: Engineering (5)
    ['mem-28', 'engineering', '纯标准库零依赖构建原则', '核心工具与静态演示构建器坚持仅用 Python 3.9+ 标准库与原生 ES2020，确保跨机器零环境漂移。', 0.93, 0.98, 4, ['“新环境克隆即可直接执行 python3 scripts/build_static_demo.py。”']],
    ['mem-29', 'engineering', '静态演示零后端零隐私红线', '演示站点通过 CSP connect-src none 物理封堵外联，构建期自动扫描绝对路径与疑似密钥。', 0.95, 0.99, 1, ['“dist-demo/ 隐私扫描 0 违规，可直接拖入 Cloudflare Pages。”']],
    ['mem-30', 'engineering', '分层自动化验证闭环', '每次改动同步运行语法校验（py_compile + node --check）、专项单测与全量 unittest 零回归检查。', 0.88, 0.96, 3, ['“全量回归套件覆盖路由、计费、配额、星云与静态演示。”']],
    ['mem-31', 'engineering', '多平台统一脱敏测试夹具', '单元测试全部在临时目录运行，严格隔离用户状态目录与真实账本，杜绝污染生产数据。', 0.84, 0.97, 2, ['“使用 tempfile.TemporaryDirectory() 构建隔离夹具。”']],
    ['mem-32', 'engineering', '发布前双语词条一致性审查', '新增界面文案同步维护中文原文与 EN 词典，中英切换无漏译、无排版截断。', 0.80, 0.94, 2, ['“交互徽章与动态提示全部随 cg-lang 实时切换。”']],
  ];

  // Intra-cluster + cross-cluster semantic links (58 weighted edges)
  const MEMORY_EDGES_SPEC = [
    // Acme Studio internal
    ['mem-01', 'mem-02', 0.92], ['mem-01', 'mem-03', 0.84], ['mem-01', 'mem-06', 0.88],
    ['mem-02', 'mem-04', 0.72], ['mem-03', 'mem-05', 0.68], ['mem-05', 'mem-06', 0.62],
    // Nova API internal
    ['mem-07', 'mem-08', 0.90], ['mem-07', 'mem-10', 0.86], ['mem-08', 'mem-09', 0.78],
    ['mem-08', 'mem-11', 0.82], ['mem-09', 'mem-10', 0.71], ['mem-10', 'mem-11', 0.76],
    // Atlas Engine internal
    ['mem-12', 'mem-13', 0.91], ['mem-12', 'mem-14', 0.85], ['mem-12', 'mem-15', 0.93],
    ['mem-13', 'mem-15', 0.88], ['mem-13', 'mem-16', 0.79], ['mem-14', 'mem-15', 0.80],
    ['mem-15', 'mem-16', 0.84],
    // Pulse UI internal
    ['mem-17', 'mem-18', 0.94], ['mem-17', 'mem-19', 0.89], ['mem-17', 'mem-21', 0.86],
    ['mem-18', 'mem-19', 0.87], ['mem-18', 'mem-20', 0.81], ['mem-19', 'mem-20', 0.85],
    ['mem-20', 'mem-21', 0.74],
    // Context Gate internal
    ['mem-22', 'mem-26', 0.91], ['mem-22', 'mem-27', 0.86], ['mem-23', 'mem-24', 0.88],
    ['mem-24', 'mem-25', 0.84], ['mem-25', 'mem-26', 0.90], ['mem-26', 'mem-27', 0.82],
    ['mem-23', 'mem-25', 0.75],
    // Engineering internal
    ['mem-28', 'mem-29', 0.93], ['mem-28', 'mem-30', 0.87], ['mem-29', 'mem-30', 0.91],
    ['mem-29', 'mem-31', 0.85], ['mem-30', 'mem-31', 0.88], ['mem-30', 'mem-32', 0.80],
    ['mem-29', 'mem-32', 0.83],
    // Cross-cluster bridges (makes the Nebula topology rich and connected!)
    ['mem-01', 'mem-13', 0.82], ['mem-02', 'mem-16', 0.77], ['mem-02', 'mem-19', 0.74],
    ['mem-05', 'mem-27', 0.79], ['mem-07', 'mem-24', 0.73], ['mem-10', 'mem-24', 0.78],
    ['mem-11', 'mem-29', 0.89], ['mem-12', 'mem-01', 0.80], ['mem-13', 'mem-18', 0.84],
    ['mem-14', 'mem-21', 0.72], ['mem-16', 'mem-20', 0.76], ['mem-17', 'mem-23', 0.81],
    ['mem-19', 'mem-24', 0.79], ['mem-21', 'mem-25', 0.77], ['mem-22', 'mem-28', 0.84],
    ['mem-23', 'mem-30', 0.75], ['mem-27', 'mem-31', 0.78], ['mem-25', 'mem-32', 0.71],
  ];

  function buildMemoryCatalog() {
    const groups = MEMORY_CLUSTERS.map(c => ({
      id: c.id,
      title: c.title,
      path: c.path,
      entries: [],
    }));
    const byCluster = new Map(groups.map(g => [g.id, g]));
    MEMORY_NODES_SPEC.forEach((n, idx) => {
      const [id, cid, title, value, weight, confidence, version, quotes] = n;
      const recordedAt = isoAt(NOW_SEC - (idx + 1) * 7200);
      byCluster.get(cid).entries.push({
        id,
        key: cid + '.' + id,
        title,
        value,
        reading_text: value,
        weight,
        confidence,
        version,
        recorded_at: recordedAt,
        updated_at: recordedAt,
        quotes,
        sources: [{ source: 'Demo MemoryOS', quote: quotes[0], recorded_at: recordedAt }],
      });
    });
    return {
      schema_version: 2,
      generated_at: state.memoryStamp,
      total: MEMORY_NODES_SPEC.length,
      hidden: 6,
      groups,
    };
  }

  function buildGalaxySnapshot() {
    const clusterTitleById = new Map(MEMORY_CLUSTERS.map(c => [c.id, c.title]));
    return {
      snapshot_notice: '',
      generated_at: state.memoryStamp,
      entities: MEMORY_CLUSTERS.map(c => ({ id: c.id, label: c.title, title: c.title })),
      nodes: MEMORY_NODES_SPEC.map((n, idx) => {
        const [id, cid, title, value, weight, confidence, version, quotes] = n;
        return {
          id,
          key: cid + '.' + id,
          title,
          label: title,
          summary: value,
          body: value,
          cluster_id: cid,
          cluster_title: clusterTitleById.get(cid) || cid,
          weight,
          confidence,
          version,
          recorded_at: isoAt(NOW_SEC - (idx + 1) * 7200),
          quotes,
        };
      }),
      edges: MEMORY_EDGES_SPEC.map(([source, target, weight]) => ({ source, target, weight })),
    };
  }

  const MEMORY_NODE_BY_ID = new Map(
    MEMORY_NODES_SPEC.map((n, idx) => [
      n[0],
      {
        id: n[0],
        cluster_id: n[1],
        title: n[2],
        value: n[3],
        weight: n[4],
        confidence: n[5],
        version: n[6],
        quotes: n[7],
        recorded_at: isoAt(NOW_SEC - (idx + 1) * 7200),
      },
    ])
  );

  // =========================================================================
  // 5. CONTROL CENTER, GROUPS, TODOS, IMPORTS, GIT-SYNC, WALLET MOCK STATE
  // =========================================================================
  const centerTasks = [
    {
      task_id: 'ctr-2026-01',
      status: 'pending_review',
      platform: 'claude',
      model: 'claude-sonnet-4-5',
      root: '/workspace/acme-studio',
      goal: 'Add zoom-to-cursor inertia and offscreen waveform tiles to Canvas 2D timeline',
      created_at: NOW_SEC - 7200,
      updated_at: NOW_SEC - 3100,
      usage: { input_tokens: 86000, output_tokens: 4030, cost_usd: 0.42 },
      changes: [
        { path: 'src/timeline/renderer.ts', added: 94, removed: 28 },
        { path: 'src/timeline/camera.ts', added: 52, removed: 11 },
      ],
      rolled_back: false,
      summary: 'Implemented exponential damping zoom anchored to cursor coordinates with 60fps offscreen waveform tiles.',
    },
    {
      task_id: 'ctr-2026-02',
      status: 'completed',
      platform: 'codex',
      model: 'gpt-5.3-codex',
      root: '/workspace/nova-api',
      goal: 'Ship sliding-window Lua rate limiter + idempotency audit test coverage',
      created_at: NOW_SEC - 28800,
      updated_at: NOW_SEC - 25200,
      usage: { input_tokens: 120700, output_tokens: 4540, cost_usd: 0.31 },
      changes: [
        { path: 'api/middleware/ratelimit.py', added: 112, removed: 34 },
        { path: 'tests/test_ratelimit.py', added: 148, removed: 0 },
      ],
      rolled_back: false,
      summary: 'All 42 rate-limit & concurrency tests green with p99 overhead 1.6ms.',
    },
  ];

  const centerSchedules = [
    {
      id: 'sch-01',
      at: NOW_SEC + 10800,
      status: 'waiting',
      task: { platform: 'claude', model: 'claude-sonnet-4-5', root: '/workspace/nova-api', goal: 'Nightly OpenAPI contract drift check' },
    },
  ];

  const centerTemplates = [
    { id: 'tpl-01', name: 'Performance Profile & Regression Guard', platform: 'claude', model: 'claude-sonnet-4-5', goal: 'Profile hot path, eliminate per-frame allocations, and verify with unit benchmarks.' },
    { id: 'tpl-02', name: 'Bilingual UI Accessibility Audit', platform: 'gemini', model: 'gemini-2.5-pro', goal: 'Audit keyboard navigation, ARIA labels, reduced-motion, and ZH/EN copy parity.' },
  ];

  const demoGroups = [
    {
      id: 'grp-acme-arch',
      name: 'Acme Studio · Architecture Room',
      project: '/workspace/acme-studio',
      archived: false,
      members: [
        { id: 'm-lead', slug: 'architect', platform: 'claude', model: 'claude-sonnet-4-5', effort: 'high', status: 'idle', mod_role: '主持' },
        { id: 'm-perf', slug: 'perf-eng', platform: 'codex', model: 'gpt-5.3-codex', effort: 'high', status: 'idle', mod_role: '' },
        { id: 'm-ui', slug: 'ui-craft', platform: 'gemini', model: 'gemini-2.5-pro', effort: 'medium', status: 'idle', mod_role: '' },
      ],
      messages: [
        { id: 1, at: NOW_SEC - 3800, sender: 'user', text: 'Let us align on the 60fps budget for timeline scrubbing + waveform zoom.' },
        { id: 2, at: NOW_SEC - 3710, sender: 'm-lead', slug: 'architect', text: 'Recommend separating static waveform peaks into cached offscreen tiles and keeping playhead + selection in a lightweight overlay pass.' },
        { id: 3, at: NOW_SEC - 3620, sender: 'm-perf', slug: 'perf-eng', text: 'Verified: using a packed Float32Array pyramid cuts frame time to 2.1ms with zero GC pauses during pinch-zoom.' },
        { id: 4, at: NOW_SEC - 3510, sender: 'm-ui', slug: 'ui-craft', text: 'Added prefers-reduced-motion fallback so inertia snaps cleanly when reduced motion is enabled.' },
      ],
    },
    {
      id: 'grp-nova-rel',
      name: 'Nova API · Release Readiness',
      project: '/workspace/nova-api',
      archived: false,
      members: [
        { id: 'm-api', slug: 'gateway', platform: 'codex', model: 'gpt-5.3-codex', effort: 'medium', status: 'idle', mod_role: '主持' },
        { id: 'm-sec', slug: 'security', platform: 'claude', model: 'claude-opus-4-5', effort: 'high', status: 'idle', mod_role: '' },
      ],
      messages: [
        { id: 1, at: NOW_SEC - 9600, sender: 'user', text: 'Checklist before shipping sliding-window rate limiter v2?' },
        { id: 2, at: NOW_SEC - 9520, sender: 'm-sec', slug: 'security', text: 'Confirmed HMAC signatures, idempotency TTL (24h), and zero secret leakage in structured logs.' },
      ],
    },
  ];

  let demoTodos = [
    { id: 'td-1', text: 'Verify Fritsch-Carlson monotone spline gap bridge on year/total cache hitrate chart', done: true, created_at: NOW_SEC - 72000, updated_at: NOW_SEC - 3600 },
    { id: 'td-2', text: 'Compare actual vs official list pricing across Claude, Codex, Gemini & DeepSeek', done: false, created_at: NOW_SEC - 14400, updated_at: NOW_SEC - 14400 },
    { id: 'td-3', text: 'Explore Memory Nebula cluster isolation and 1-hop neighbor navigation', done: false, created_at: NOW_SEC - 3600, updated_at: NOW_SEC - 3600 },
  ];

  let demoImports = [
    {
      id: 'imp-acme-spec',
      name: 'acme-studio-v2-spec.md',
      size: 1420,
      added_at: NOW_SEC - 86400,
      content: '# Acme Studio v2 Rendering Spec\n\n- Target 60fps across 64 audio/video tracks.\n- Cursor-anchored exponential damping zoom.\n- Atomic project snapshots via temp file + fsync.\n',
    },
    {
      id: 'imp-nova-rfc',
      name: 'nova-api-ratelimit-rfc.md',
      size: 1280,
      added_at: NOW_SEC - 43200,
      content: '# Nova API Sliding-Window Rate Limiter RFC\n\n- Atomic Redis Lua script with millisecond precision.\n- Per-tenant burst allowance + Retry-After header.\n- Structured trace logging with automatic credential redaction.\n',
    },
  ];

  const demoGitRepos = [
    { name: 'acme-studio', status: 'ok', mode: 'auto', branch: 'main', path: '/workspace/acme-studio', has_remote: true, pending_changes: 0, last_sync: NOW_SEC - 180, last_check: NOW_SEC - 45, last_result: 'Synced cleanly (origin/main)', status_reason: '' },
    { name: 'nova-api', status: 'ok', mode: 'auto', branch: 'main', path: '/workspace/nova-api', has_remote: true, pending_changes: 2, last_sync: NOW_SEC - 620, last_check: NOW_SEC - 45, last_result: '2 uncommitted files waiting for commit', status_reason: '' },
    { name: 'atlas-engine', status: 'ok', mode: 'auto', branch: 'perf/spatial-hash', path: '/workspace/atlas-engine', has_remote: true, pending_changes: 0, last_sync: NOW_SEC - 1840, last_check: NOW_SEC - 45, last_result: 'Up to date', status_reason: '' },
    { name: 'pulse-ui', status: 'paused', mode: 'auto', branch: 'main', path: '/workspace/pulse-ui', has_remote: true, pending_changes: 0, last_sync: NOW_SEC - 5400, last_check: NOW_SEC - 45, last_result: 'Paused by user', status_reason: '' },
  ];

  // Mutable Wallet state seeded from real console_wallet.Wallets default catalog
  const walletState = JSON.parse(JSON.stringify(WALLET_SEED));

  // =========================================================================
  // 6. REQUEST ROUTER & FETCH INTERCEPTOR
  // =========================================================================
  function jsonResp(data, status, extraHeaders) {
    const headers = Object.assign(
      { 'Content-Type': 'application/json; charset=utf-8' },
      extraHeaders || {}
    );
    return new Response(JSON.stringify(data), { status: status || 200, headers });
  }

  function parseBody(init) {
    if (!init || init.body == null) return {};
    if (typeof init.body === 'string') {
      try {
        return JSON.parse(init.body);
      } catch (_e) {
        return {};
      }
    }
    return {};
  }

  function routeApi(rawPath, method, query, body) {
    const path = rawPath.replace(/^\/+/, '');
    const m = (method || 'GET').toUpperCase();

    // --- Core Stats & Bundle ---
    if (path === 'v1/stats') {
      const data = computeStats(
        query.get('period') || 'all',
        query.get('platform') || 'all',
        query.get('day') || null,
        query.get('model') || null
      );
      return jsonResp(data, 200, { 'X-Stats-Version': 'demo-v' + state.statsVersion + '-' + state.costMode });
    }
    if (path === 'v1/stats_bundle') {
      const data = computeStatsBundle(query.get('periods'), query.get('platforms'));
      return jsonResp(data, 200, { 'X-Stats-Version': data.version });
    }

    // --- Request Detail ---
    if (path === 'v1/request-detail') {
      const rid = query.get('id') || '';
      const t = TURN_BY_ID.get(rid) || ALL_TURNS[0];
      const req = serializeTurn(t, state.costMode);
      const dur = t.duration_ms || 0;
      return jsonResp({
        id: req.id,
        request: req,
        timing: dur
          ? {
              prepare_ms: Math.round(dur * 0.08),
              ttfb_ms: Math.round(dur * 0.24),
              total_ms: dur,
              gate_ms: t.before_est ? 92 : null,
            }
          : null,
        logs: [
          {
            source: 'Demo Request Summary',
            content:
              'Project: ' + t.project + ' (' + t.root + ')\n' +
              'Platform / Model: ' + t.platform + ' · ' + t.model + '\n' +
              'Input: ' + t.actual_input.toLocaleString() + ' tok (Cached: ' + t.cached.toLocaleString() + ' tok) · Output: ' + t.actual_output.toLocaleString() + ' tok\n' +
              (t.before_est ? 'Context Gate Pack: ' + t.before_est.toLocaleString() + ' → ' + t.after_est.toLocaleString() + ' est. tok\n' : '') +
              'Status: ' + t.status + ' (Interactive Demo Synthetic Record)',
          },
        ],
        notice: getLang() === 'en'
          ? 'Synthetic sample record generated locally in Demo Mode.'
          : '演示版模拟记录：由浏览器本地 Mock 引擎实时生成。',
      });
    }

    // --- Search & Search Detail ---
    if (path === 'v1/search') {
      const q = (query.get('q') || '').trim().toLowerCase();
      const offset = Math.max(0, Number(query.get('offset') || 0));
      const pool = [];
      for (const n of MEMORY_NODES_SPEC) {
        pool.push({ id: n[0], source: '共享记忆', summary: n[2] + ' — ' + n[3], detail: n[3] + '\n\n依据：' + (n[7][0] || '') });
      }
      for (const g of GATE_TASKS) {
        pool.push({ id: g.task_id, source: '压缩任务', summary: g.platform + ' · ' + g.request, detail: JSON.stringify(g, null, 2) });
      }
      for (const t of ALL_TURNS.slice(0, 40)) {
        pool.push({ id: t.id, source: '账本请求', summary: t.platform + ' / ' + t.model + ' · ' + t.project + ' · ' + t.actual_input + ' in / ' + t.actual_output + ' out', detail: JSON.stringify(serializeTurn(t, state.costMode), null, 2) });
      }
      const matched = q ? pool.filter(x => (x.id + ' ' + x.source + ' ' + x.summary).toLowerCase().includes(q)) : pool.slice(0, 15);
      const page = matched.slice(offset, offset + 20);
      return jsonResp({
        query: q,
        total: matched.length,
        has_more: offset + page.length < matched.length,
        results: page.map(({ id, source, summary }) => ({ id, source, summary })),
        warnings: [],
        notice: getLang() === 'en' ? 'Demo local index' : '演示本地索引',
      });
    }
    if (path === 'v1/search-detail') {
      const id = query.get('id') || '';
      const mem = MEMORY_NODE_BY_ID.get(id);
      if (mem) {
        return jsonResp({ id, source: '共享记忆', title: mem.title, content: mem.value + '\n\n' + (mem.quotes[0] || '') });
      }
      const gt = GATE_TASKS.find(x => x.task_id === id);
      if (gt) {
        return jsonResp({ id, source: '压缩任务', title: gt.request, content: JSON.stringify(gt, null, 2) });
      }
      const turn = TURN_BY_ID.get(id);
      if (turn) {
        return jsonResp({ id, source: '账本请求', title: turn.platform + ' · ' + turn.model, content: JSON.stringify(serializeTurn(turn, state.costMode), null, 2) });
      }
      return jsonResp({ id, source: '演示记录', title: id, content: 'Sample demo detail for ' + id });
    }

    // --- Gate Task Log & Output ---
    if (path === 'v1/gate-task-log' || path === 'v1/gate-task-output') {
      const id = query.get('id') || '';
      const gt = GATE_TASKS.find(x => x.task_id === id) || GATE_TASKS[0];
      const text = path === 'v1/gate-task-output'
        ? JSON.stringify({ task_id: gt.task_id, root: gt.root, platform: gt.platform, model: gt.model, estimates: gt.estimates, core_memory_preserved: true, ready_to_send: true, demo: true }, null, 2)
        : gt.stream.map(e => isoAt(e.at) + ' [' + e.type.toUpperCase() + '] ' + e.summary).join('\n');
      return jsonResp({ ok: true, id: gt.task_id, path: gt.output, content: text, text, lines: text.split('\n') });
    }

    // --- Settings: Cost Mode, Hotkey, Butler, Open App ---
    if (path === 'v1/settings/cost-mode') {
      if (m === 'POST' && (body.mode === 'actual' || body.mode === 'official')) {
        state.costMode = body.mode;
        state.statsVersion += 1;
      }
      return jsonResp({ ok: true, mode: state.costMode });
    }
    if (path === 'v1/settings/hotkey') {
      if (m === 'POST' && body.hotkey) state.hotkey = String(body.hotkey);
      return jsonResp({ ok: true, hotkey: state.hotkey });
    }
    if (path === 'v1/settings/butler') {
      if (m === 'POST') {
        Object.assign(state.butlerSettings, body);
      }
      return jsonResp({ ok: true, settings: state.butlerSettings, label: state.butlerSettings.provider + ' · ' + state.butlerSettings.model });
    }
    if (path === 'v1/butler') {
      return jsonResp({
        ok: true,
        id: 'butler-demo-1',
        status: 'done',
        answer: getLang() === 'en'
          ? 'Demo Butler: All 5 platforms are healthy, cache hit rate averages 72.4%, and Context Gate Pack reduced input tokens by ~63% across recent A/B tasks.'
          : '演示管家汇报：当前 5 个平台运行正常，整体缓存命中率 72.4%，近期 A/B 对照任务平均节省约 63% 输入 Token。',
      });
    }
    if (path === 'v1/open-app') {
      return jsonResp({
        ok: true,
        demo: true,
        app: body.app || '',
        message: getLang() === 'en' ? 'Simulated app launch in Demo Mode' : '演示模式：已模拟发起打开本地应用',
      });
    }

    // --- Subscription Quotas ---
    if (path === 'v1/quota') {
      return jsonResp(getQuotaSnapshot());
    }
    if (path === 'v1/quota/usage') {
      return jsonResp(getQuotaUsage(query));
    }
    if (path === 'v1/quota/refresh') {
      const p = body.platform;
      const targets = p && quotaState[p] ? [p] : Object.keys(quotaState);
      const now = Math.floor(Date.now() / 1000);
      targets.forEach(k => {
        quotaState[k].checked_at = now;
        quotaState[k].updated_at = now;
        quotaState[k].next_at = now + (quotaState[k].settings.interval || 300);
      });
      return jsonResp(getQuotaSnapshot());
    }
    if (path === 'v1/quota/settings') {
      for (const k of Object.keys(body || {})) {
        if (quotaState[k] && typeof body[k] === 'object') {
          Object.assign(quotaState[k].settings, body[k]);
        }
      }
      return jsonResp(getQuotaSnapshot());
    }
    if (path === 'v1/quota/claude-login') {
      return jsonResp({ ok: true, demo: true, message: getLang() === 'en' ? 'Demo session already linked.' : '演示模式：账号已处于模拟登录状态。' });
    }

    // --- Model Router ---
    if (path === 'v1/router') {
      return jsonResp(getRouterSnapshot(query.get('period') || 'all', query.get('provider') || 'all'));
    }
    if (path === 'v1/router/quotas/cache') {
      return jsonResp({ cached: getRouterQuotasReport(query.get('includeDisabled') === '1') });
    }
    if (path === 'v1/router/capabilities') {
      return jsonResp(getRouterCapabilities());
    }
    if (path === 'v1/router/zcode') {
      return jsonResp({
        connected: true,
        models: routerModels.map(m => ({ id: m.modelId, label: m.displayName, provider: m.providerName, selected: true })),
        accounts: [{ id: 'demo-zcode', label: 'Acme Studio ZCode (Demo)', selected: true }],
      });
    }
    if (path === 'v1/router/zcode/sync') {
      return jsonResp({ ok: true, synced: (body.model_ids || []).length || routerModels.length, message: getLang() === 'en' ? 'Simulated ZCode sync complete.' : '演示模式：已模拟同步模型配置到 ZCode。' });
    }
    if (path === 'v1/router/quick-shim' || path === 'v1/router/chatgpt-shim') {
      return jsonResp({
        connected: true,
        running: true,
        activeProfile: 'demo-pool-1',
        allow_credit: false,
        auto_reset: false,
        accounts: [
          { id: 'demo-pool-1', email: 'pool-a@acme.example', display_name: 'Acme Pool A', status: 'ok', remaining_pct: 82, models: ['gpt-5.3-codex', 'gpt-5.2-codex'] },
          { id: 'demo-pool-2', email: 'pool-b@acme.example', display_name: 'Acme Pool B', status: 'ok', remaining_pct: 69, models: ['gpt-5.3-codex'] },
        ],
        credits: { scopes: [] },
      });
    }
    if (path === 'v1/router/quick-shim/action' || path === 'v1/router/chatgpt-shim/action') {
      return jsonResp({ ok: true, demo: true, message: getLang() === 'en' ? 'Simulated pool action succeeded.' : '演示模式：号池操作已模拟执行成功。' });
    }
    if (path === 'v1/router/action') {
      const cmd = body.command || '';
      const args = body.args || {};
      if (cmd === 'query_all_quotas') {
        return jsonResp(getRouterQuotasReport(args.includeDisabled));
      }
      if (cmd === 'query_provider_quotas') {
        const rep = getRouterQuotasReport(args.includeDisabled);
        const found = rep.providers.find(p => String(p.providerId) === String(args.providerId)) || rep.providers[0];
        return jsonResp(found);
      }
      if (cmd === 'list_provider_keys') {
        const rep = getRouterQuotasReport(true);
        const found = rep.providers.find(p => String(p.providerId) === String(args.providerId));
        return jsonResp({ keys: found ? found.keys : [{ keyId: 51, label: 'Local Key', masked: 'demo-local-••••', enabled: true, status: 'ok' }] });
      }
      if (cmd === 'test_keys' || cmd === 'test_provider_connection') {
        return jsonResp({ ok: true, latencyMs: 148, results: [{ ok: true, latencyMs: 148, status: 'ok' }], message: 'OK · 148 ms (Demo)' });
      }
      if (cmd === 'get_local_api_key' || cmd === 'regenerate_local_api_key') {
        if (cmd === 'regenerate_local_api_key') state.routerLocalKey = 'cg-demo-local-key-' + Math.random().toString(16).slice(2, 10);
        return jsonResp({ key: state.routerLocalKey });
      }
      if (cmd === 'update_settings') {
        Object.assign(state.routerSettings, args.input || args);
        return jsonResp({ ok: true, settings: state.routerSettings });
      }
      if (cmd === 'clear_logs') {
        routerLogs = [];
        return jsonResp({ ok: true });
      }
      if (cmd === 'list_bedrock_models') {
        return jsonResp({ models: [] });
      }
      if (cmd === 'bedrock_sync_status') {
        return jsonResp({ synced: true, lastAt: Date.now() - 60000 });
      }
      return jsonResp({ ok: true, demo: true, command: cmd, message: getLang() === 'en' ? 'Simulated router action succeeded.' : '演示模式：路由操作已模拟完成。' });
    }

    // --- Shared Memory & Memory Nebula ---
    if (path === 'v1/memory') {
      const since = query.get('since') || '';
      const unchanged = since && since === state.memoryStamp;
      return jsonResp({
        catalog: unchanged ? null : buildMemoryCatalog(),
        generated_at: state.memoryStamp,
        error: '',
        error_code: '',
        sync: { status: 'idle', message: '' },
      });
    }
    if (path === 'v1/memory/galaxy-data') {
      const cmd = body.command || query.get('command') || 'snapshot';
      const args = Array.isArray(body.args) ? body.args : [];
      if (cmd === 'snapshot') {
        return jsonResp(buildGalaxySnapshot());
      }
      if (cmd === 'detail') {
        const nid = String(args[0] || '');
        const node = MEMORY_NODE_BY_ID.get(nid) || MEMORY_NODE_BY_ID.get('mem-01');
        return jsonResp({
          event: {
            id: node.id,
            title: node.title,
            summary: node.value,
            version: node.version,
            recorded_at: node.recorded_at,
            ir: { reading_text: node.value, value: node.value },
          },
          evidence: node.quotes.map(q => ({ quote: q, source: 'Demo MemoryOS', recorded_at: node.recorded_at })),
          raw: { id: node.id, cluster: node.cluster_id, weight: node.weight, confidence: node.confidence, demo: true },
        });
      }
      if (cmd === 'search') {
        const q = String(args[0] || '').trim().toLowerCase();
        const hits = MEMORY_NODES_SPEC
          .filter(n => !q || (n[2] + ' ' + n[3] + ' ' + n[1]).toLowerCase().includes(q))
          .map(n => ({ id: n[0], title: n[2], score: n[4] }));
        return jsonResp(hits);
      }
      return jsonResp({ ok: true });
    }
    if (path === 'v1/memory/live') {
      return jsonResp({
        busy: false,
        note: getLang() === 'en' ? 'Live memory stream (sample events)' : '记忆实时事件流（演示样本）',
        sources: ['Acme Studio', 'Nova API', 'Atlas Engine'],
        recall: {
          seconds: '0.18',
          question: 'What is the target frame budget and zoom curve in Acme Studio?',
          answer: '60fps via offscreen waveform tiles + cursor-anchored exponential damping (1 - exp(-dt/tau)).',
        },
        memories: [
          {
            version: 4,
            value: '将时间轴波形与关键帧图层分离到离屏 Canvas，缩放帧率稳定在 60fps。',
            host: 'demo-workstation',
            source: 'Acme Studio',
            updated: NOW_SEC - 620,
            history: [
              { version: 3, value: '时间轴使用主线程实时绘制波形，长项目缩放偶发掉帧。' },
              { version: 4, value: '将时间轴波形与关键帧图层分离到离屏 Canvas，缩放帧率稳定在 60fps。' },
            ],
          },
          {
            version: 3,
            value: '趋势图曲线使用 Fritsch-Carlson 保单调三次样条，无输入空档月断线桥接不跌 0%。',
            host: 'demo-workstation',
            source: 'Context Gate',
            updated: NOW_SEC - 1840,
            history: [{ version: 3, value: '趋势图曲线使用 Fritsch-Carlson 保单调三次样条，无输入空档月断线桥接不跌 0%。' }],
          },
        ],
        events: [
          { at: NOW_SEC - 180, kind: 'sync', title: 'Updated Memory Nebula graph (32 nodes, 58 links)', source: 'MemoryOS Demo' },
          { at: NOW_SEC - 620, kind: 'extract', title: 'Consolidated Acme Studio GPU compositing decision (v4)', source: 'Acme Studio' },
          { at: NOW_SEC - 1540, kind: 'extract', title: 'Recorded Nova API sliding-window rate limiter p99 benchmark', source: 'Nova API' },
        ],
      });
    }
    if (path === 'v1/memory/queue-status') {
      return jsonResp(Object.assign({}, state.memoryQueue));
    }
    if (path === 'v1/memory/process') {
      state.memoryQueue.pending = 0;
      state.memoryQueue.draining = false;
      state.memoryQueue.flush_requested = false;
      state.memoryQueue.last_processed_at = Math.floor(Date.now() / 1000);
      state.memoryQueue.message = getLang() === 'en'
        ? 'Demo: processed pending memory items cleanly.'
        : '演示模式：已完成待处理记忆整理。';
      return jsonResp(Object.assign({}, state.memoryQueue));
    }
    if (path === 'v1/memory/sync') {
      state.memoryStamp = new Date().toISOString();
      return jsonResp({ ok: true, catalog: buildMemoryCatalog(), generated_at: state.memoryStamp, sync: { status: 'idle', message: getLang() === 'en' ? 'Demo memory synced.' : '演示记忆文档已刷新。' } });
    }
    if (path === 'v1/memory/export' || path === 'v1/memory/open-folder') {
      return jsonResp({ ok: true, demo: true, message: getLang() === 'en' ? 'Simulated action completed in Demo Mode.' : '演示模式：操作已模拟完成。' });
    }

    // --- Control Center ---
    if (path === 'v1/center/tasks') {
      return jsonResp({
        tasks: centerTasks,
        group_outcomes: [],
        external_outcomes: [],
        projects: PROJECTS.map(p => p.root),
      });
    }
    if (path === 'v1/center/create') {
      const id = 'ctr-demo-' + (centerTasks.length + 1);
      const task = {
        task_id: id,
        status: 'pending_review',
        platform: body.platform || 'claude',
        model: body.model || 'claude-sonnet-4-5',
        root: body.root || PROJECTS[0].root,
        goal: body.goal || 'Demo dispatched task',
        created_at: Math.floor(Date.now() / 1000),
        updated_at: Math.floor(Date.now() / 1000),
        usage: { input_tokens: 32400, output_tokens: 1280, cost_usd: 0.14 },
        changes: [{ path: 'src/demo_patch.ts', added: 24, removed: 4 }],
        rolled_back: false,
        summary: getLang() === 'en' ? 'Simulated task finished cleanly in Demo Mode.' : '演示模式：模拟任务已执行完毕，等待验收。',
      };
      centerTasks.unshift(task);
      return jsonResp({ ok: true, task });
    }
    if (path === 'v1/center/changes') {
      const id = query.get('id') || '';
      const t = centerTasks.find(x => x.task_id === id) || centerTasks[0];
      return jsonResp({ task_id: t.task_id, changes: t.changes || [], diff: '--- a/src/demo.ts\n+++ b/src/demo.ts\n@@ -1,3 +1,5 @@\n+// Demo synthetic diff preview\n export const ready = true;\n' });
    }
    if (path === 'v1/center/accept' || path === 'v1/center/stop' || path === 'v1/center/rollback') {
      const t = centerTasks.find(x => x.task_id === body.id);
      if (t) {
        if (path.endsWith('accept')) t.status = 'completed';
        if (path.endsWith('stop')) t.status = 'stopped';
        if (path.endsWith('rollback')) t.rolled_back = true;
      }
      return jsonResp({ ok: true, task: t || null });
    }
    if (path === 'v1/center/schedules') {
      return jsonResp(centerSchedules);
    }
    if (path === 'v1/center/schedule-create') {
      const item = { id: 'sch-' + (centerSchedules.length + 1), at: body.at || (NOW_SEC + 7200), status: 'waiting', task: body.task || {} };
      centerSchedules.push(item);
      return jsonResp({ ok: true, schedule: item });
    }
    if (path === 'v1/center/schedule-cancel') {
      const idx = centerSchedules.findIndex(x => x.id === body.id);
      if (idx >= 0) centerSchedules.splice(idx, 1);
      return jsonResp({ ok: true });
    }
    if (path === 'v1/center/templates') {
      return jsonResp(centerTemplates);
    }
    if (path === 'v1/center/template-save') {
      const tpl = { id: 'tpl-' + (centerTemplates.length + 1), name: body.name || 'Custom Demo Template', platform: body.platform || 'claude', model: body.model || 'claude-sonnet-4-5', goal: body.goal || '' };
      centerTemplates.push(tpl);
      return jsonResp({ ok: true, template: tpl });
    }
    if (path === 'v1/center/template-delete') {
      const idx = centerTemplates.findIndex(x => x.id === body.id);
      if (idx >= 0) centerTemplates.splice(idx, 1);
      return jsonResp({ ok: true });
    }
    if (path === 'v1/center/usage-alert') {
      if (m === 'POST') Object.assign(state.usageAlert, body);
      return jsonResp(state.usageAlert);
    }
    if (path === 'v1/center/diagnostics') {
      return jsonResp({
        ok: true,
        checks: [
          { name: 'Static Demo Engine', status: 'ok', detail: 'Zero backend · 100% browser-side mock' },
          { name: 'Privacy Redline', status: 'ok', detail: 'Zero local paths, keys, or personal data' },
          { name: 'Chart Spline Gap Check', status: 'ok', detail: 'Intentional gap month: ' + GAP_MONTH_KEY },
        ],
      });
    }
    if (path === 'v1/center/pick-root' || path === 'v1/center/add-root') {
      return jsonResp({ ok: true, path: PROJECTS[0].root });
    }

    // --- Groups ---
    if (path === 'v1/groups') {
      const gid = query.get('id') || demoGroups[0].id;
      const active = demoGroups.find(g => g.id === gid) || demoGroups[0];
      return jsonResp({
        groups: demoGroups.filter(g => !g.archived).map(g => ({ id: g.id, name: g.name, project: g.project })),
        archived_groups: demoGroups.filter(g => g.archived).map(g => ({ id: g.id, name: g.name })),
        group: active,
        members: active.members,
        messages: active.messages,
        models: { claude: ['claude-sonnet-4-5', 'claude-opus-4-5'], codex: ['gpt-5.3-codex', 'gpt-5.2-codex'], gemini: ['gemini-2.5-pro', 'gemini-2.5-flash'] },
        efforts: { 'claude-sonnet-4-5': ['low', 'medium', 'high'], 'claude-opus-4-5': ['medium', 'high', 'xhigh'], 'gpt-5.3-codex': ['low', 'medium', 'high', 'xhigh'], 'gemini-2.5-pro': ['low', 'medium', 'high'] },
        mod_defaults: { claude: 'claude-sonnet-4-5', codex: 'gpt-5.3-codex' },
        projects: PROJECTS.map(p => p.root),
      });
    }
    if (path === 'v1/groups/send') {
      const g = demoGroups.find(x => x.id === body.group) || demoGroups[0];
      const nextId = (g.messages.length ? g.messages[g.messages.length - 1].id : 0) + 1;
      const now = Math.floor(Date.now() / 1000);
      if (body.text) {
        g.messages.push({ id: nextId, at: now, sender: 'user', text: String(body.text) });
        const lead = g.members[0];
        g.messages.push({
          id: nextId + 1,
          at: now + 1,
          sender: lead.id,
          slug: lead.slug,
          text: getLang() === 'en'
            ? '[Demo Reply] Received your message in ' + g.name + '. All checks remain green.'
            : '[演示回复] 已在「' + g.name + '」收到消息，当前架构方案与测试均处于正常状态。',
        });
      }
      return jsonResp({ ok: true, group: g.id });
    }
    if (path.startsWith('v1/groups/')) {
      return jsonResp({ ok: true, messages: [], items: [] });
    }

    // --- Todos ---
    if (path === 'v1/todos' || path.startsWith('v1/todos/')) {
      if (m === 'POST') {
        if (path === 'v1/todos/add' || path === 'v1/todos') {
          if (body.text) {
            demoTodos.unshift({ id: 'td-' + Date.now(), text: String(body.text), done: false, created_at: Math.floor(Date.now() / 1000), updated_at: Math.floor(Date.now() / 1000) });
          }
        } else if (path === 'v1/todos/toggle' && body.id) {
          const item = demoTodos.find(x => x.id === body.id);
          if (item) item.done = body.done !== undefined ? !!body.done : !item.done;
        } else if (path === 'v1/todos/edit' && body.id) {
          const item = demoTodos.find(x => x.id === body.id);
          if (item && body.text) item.text = String(body.text);
        } else if (path === 'v1/todos/delete') {
          const ids = new Set(body.ids || (body.id ? [body.id] : []));
          demoTodos = demoTodos.filter(x => !ids.has(x.id));
        }
      }
      const open = demoTodos.filter(x => !x.done).length;
      const done = demoTodos.length - open;
      return jsonResp({ items: demoTodos, open, done });
    }

    // --- Imports ---
    if (path === 'v1/imports') {
      return jsonResp({ items: demoImports.map(({ id, name, size, added_at }) => ({ id, name, size, added_at })) });
    }
    if (path === 'v1/imports/preview') {
      const id = query.get('id') || '';
      const item = demoImports.find(x => x.id === id) || demoImports[0];
      return jsonResp({ id: item.id, name: item.name, content: item.content, total: item.content.length, offset: 0, has_more: false });
    }
    if (path === 'v1/imports/compare') {
      const l = demoImports.find(x => x.id === body.left) || demoImports[0];
      const r = demoImports.find(x => x.id === body.right) || demoImports[1] || demoImports[0];
      return jsonResp({ left: l, right: r, diff: '- ' + l.name + '\n+ ' + r.name + '\n' });
    }
    if (path === 'v1/imports/delete') {
      const ids = new Set(body.ids || []);
      demoImports = demoImports.filter(x => !ids.has(x.id));
      return jsonResp({ ok: true });
    }
    if (path === 'v1/imports/add') {
      const item = { id: 'imp-' + Date.now(), name: body.name || 'demo-upload.md', size: 256, added_at: Math.floor(Date.now() / 1000), content: '# Uploaded in Demo Mode\n\nStored in browser memory only.' };
      demoImports.unshift(item);
      return jsonResp({ ok: true, item });
    }

    // --- Git Sync ---
    if (path === 'v1/git-sync') {
      return jsonResp({
        device: 'Acme Workstation (Demo)',
        data_sync: { state: 'ok', at: Math.floor(Date.now() / 1000) - 4 },
        summary: { total: demoGitRepos.length, ok: 3, paused: 1, error: 0, disabled: 0 },
        repos: demoGitRepos,
        events: [
          { at: NOW_SEC - 180, repo: 'acme-studio', level: 'ok', message: 'Fast-forward push succeeded (main)' },
          { at: NOW_SEC - 620, repo: 'nova-api', level: 'info', message: 'Detected 2 local edits awaiting commit' },
          { at: NOW_SEC - 1840, repo: 'atlas-engine', level: 'ok', message: 'Branch perf/spatial-hash synced' },
        ],
      });
    }
    if (path.startsWith('v1/git-sync/')) {
      const r = demoGitRepos.find(x => x.name === body.name);
      if (r) {
        if (path.endsWith('/pause')) r.status = 'paused';
        else if (path.endsWith('/resume') || path.endsWith('/retry')) r.status = 'ok';
        else if (path.endsWith('/toggle')) r.status = body.on ? 'ok' : 'disabled';
      }
      return jsonResp({ ok: true, demo: true });
    }

    // --- Wallet ---
    if (path.startsWith('v1/wallet/')) {
      const sub = path.slice('v1/wallet/'.length);
      if (sub === 'bootstrap') return jsonResp(walletState.bootstrap);
      if (sub === 'ledger') return jsonResp(walletState.ledger || { entries: [] });
      if (sub === 'reservations') return jsonResp(walletState.reservations || { reservations: [] });
      if (sub === 'usage') return jsonResp({ summary: { totalSpend: '419.15', totalRequests: ALL_TURNS.length }, byProvider: [], byModel: [] });
      if (sub === 'settings' && (m === 'PATCH' || m === 'POST')) {
        Object.assign(walletState.bootstrap.settings, body);
        return jsonResp({ settings: walletState.bootstrap.settings });
      }
      if (sub === 'calculate') {
        const inp = Number(body.inputTokens || 100000);
        const out = Number(body.outputTokens || 20000);
        const est = roundTo((inp * 3.0 + out * 15.0) / 1e6, 4);
        return jsonResp({ estimatedCost: String(est), currency: 'USD', breakdown: { input: String(roundTo((inp * 3.0) / 1e6, 4)), output: String(roundTo((out * 15.0) / 1e6, 4)) } });
      }
      if (sub === 'wallets' && m === 'POST') {
        const w = {
          id: 'w-demo-' + Date.now(),
          name: body.name || 'New Demo Wallet',
          provider: body.provider || 'OpenAI',
          type: 'MANUAL',
          currency: body.currency || 'USD',
          initialCredit: String(body.initialCredit || '100'),
          currentBalance: String(body.currentBalance || body.initialCredit || '100'),
          status: 'ACTIVE',
          notes: body.notes || '',
        };
        walletState.bootstrap.wallets.push(w);
        return jsonResp({ wallet: w, bootstrap: walletState.bootstrap });
      }
      return jsonResp({ ok: true, demo: true, bootstrap: walletState.bootstrap });
    }

    // --- Health & Catch-all ---
    if (path === 'v1/console/health') {
      return jsonResp({ service: 'context-gate-console', demo: true, pid: 1, app_owner: 'demo', memory_documents: 'readable' });
    }
    return jsonResp({ ok: true, demo: true, route: path });
  }

  // Install window.fetch interceptor BEFORE any console inline script executes
  const nativeFetch = typeof window !== 'undefined' && typeof window.fetch === 'function' ? window.fetch.bind(window) : null;

  function mockFetch(input, init) {
    const rawUrl = typeof input === 'string' ? input : (input && input.url ? input.url : '');
    const method = (init && init.method) || (typeof input === 'object' && input && input.method) || 'GET';

    // Handle AbortSignal cleanly if already aborted
    if (init && init.signal && init.signal.aborted) {
      const err = new Error('The operation was aborted.');
      err.name = 'AbortError';
      return Promise.reject(err);
    }

    let pathname = rawUrl;
    let search = '';
    try {
      const base = typeof location !== 'undefined' && location.href ? location.href : 'https://demo.invalid/';
      const u = new URL(rawUrl, base);
      pathname = u.pathname;
      search = u.search;
    } catch (_e) {
      const qIdx = rawUrl.indexOf('?');
      if (qIdx >= 0) {
        pathname = rawUrl.slice(0, qIdx);
        search = rawUrl.slice(qIdx);
      }
    }

    // Hard redline: never make external network requests from the static demo.
    // Checked before API routing so absolute cross-origin URLs are always blocked.
    if (/^(https?:)?\/\//i.test(rawUrl)) {
      const origin = typeof location !== 'undefined' && location.origin && location.origin !== 'null' ? location.origin : '';
      if (!origin || !(rawUrl === origin || rawUrl.startsWith(origin + '/'))) {
        return Promise.resolve(jsonResp({ ok: true, demo: true, blocked_external: true }));
      }
    }

    const v1Idx = pathname.indexOf('v1/');
    if (v1Idx >= 0) {
      const relPath = pathname.slice(v1Idx);
      const query = new URLSearchParams(search);
      const body = parseBody(init);
      return Promise.resolve(routeApi(relPath, method, query, body));
    }

    return nativeFetch ? nativeFetch(input, init) : Promise.resolve(jsonResp({ ok: true, demo: true }));
  }

  if (typeof window !== 'undefined') {
    window.fetch = mockFetch;
    window.__CONTEXT_GATE_DEMO__ = {
      version: DEMO_MODE_VERSION,
      gapMonth: GAP_MONTH_KEY,
      turnCount: ALL_TURNS.length,
      routeApi,
      computeStats,
    };
  }

  // =========================================================================
  // 7. RESTRAINED BILINGUAL DEMO BADGE & CLASSIC IFRAME FALLBACK
  // =========================================================================
  function mountDemoChrome() {
    if (typeof document === 'undefined') return;
    if (!document.getElementById('cg-demo-badge-style')) {
      const st = document.createElement('style');
      st.id = 'cg-demo-badge-style';
      st.textContent = [
        '.cg-demo-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 9px;margin:0 0 8px;border-radius:999px;font-size:11px;font-weight:500;letter-spacing:.01em;line-height:1.2;color:var(--muted);background:color-mix(in srgb,var(--accent) 9%,transparent);border:1px solid color-mix(in srgb,var(--accent) 26%,var(--line));user-select:none;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;transition:opacity .18s ease,border-color .18s ease}',
        '.cg-demo-badge:hover{color:var(--text);border-color:color-mix(in srgb,var(--accent) 48%,var(--line))}',
        '.cg-demo-dot{width:6px;height:6px;border-radius:50%;flex:none;background:var(--accent);box-shadow:0 0 6px color-mix(in srgb,var(--accent) 65%,transparent)}',
        '.cg-demo-short{display:none;font-size:10px;letter-spacing:.04em;font-weight:600}',
        'body.sidemini .cg-demo-badge{padding:3px 6px;justify-content:center;gap:0;width:fit-content;margin:0 auto 6px}',
        'body.sidemini .cg-demo-full,body.sidemini .cg-demo-dot{display:none}',
        'body.sidemini .cg-demo-short{display:inline}',
      ].join('\n');
      document.head.appendChild(st);
    }

    const footer = document.querySelector('#sidenav .nav-footer');
    if (footer && !document.getElementById('cg-demo-badge')) {
      const badge = document.createElement('div');
      badge.id = 'cg-demo-badge';
      badge.className = 'cg-demo-badge';
      badge.setAttribute('role', 'status');
      const syncLabel = () => {
        const en = getLang() === 'en';
        const full = en ? 'Interactive Demo · Sample Data' : '演示版 · 模拟数据';
        badge.title = full;
        badge.innerHTML =
          '<span class="cg-demo-dot" aria-hidden="true"></span>' +
          '<span class="cg-demo-full">' + full + '</span>' +
          '<span class="cg-demo-short">DEMO</span>';
      };
      syncLabel();
      footer.insertBefore(badge, footer.firstChild);
    }

    // Gracefully handle "Classic View" iframe toggle in Memory Nebula so it never triggers a 404
    const frame = document.getElementById('memory-galaxy-frame');
    if (frame) {
      const setFallbackDoc = () => {
        const en = getLang() === 'en';
        frame.removeAttribute('src');
        frame.srcdoc =
          '<!doctype html><html><body style="margin:0;height:100vh;display:grid;place-items:center;font-family:system-ui,-apple-system,sans-serif;background:#0d1017;color:#cbd5e1;text-align:center;padding:24px">' +
          '<div><p style="font-size:15px;font-weight:600;margin:0 0 8px">' +
          (en ? 'Native 60fps Canvas 2D Nebula Active' : '原生 60fps Canvas 2D 记忆星云已就绪') +
          '</p><p style="font-size:13px;opacity:.75;margin:0">' +
          (en ? 'Click "Back to Nebula Canvas" above to explore all 32 interactive nodes.' : '请点击上方「返回星云画布」体验完整的 32 节点交互式记忆星云。') +
          '</p></div></body></html>';
      };
      const legacyBtn = document.getElementById('nebula-legacy-toggle');
      if (legacyBtn) {
        legacyBtn.addEventListener('click', setFallbackDoc);
      }
    }
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mountDemoChrome);
    } else {
      mountDemoChrome();
    }
  }

  // Export for Node.js unit test verification when loaded in CommonJS
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { mockFetch, routeApi, computeStats, computeStatsBundle, GAP_MONTH_KEY, ALL_TURNS };
  }
})();
