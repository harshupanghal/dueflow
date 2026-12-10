# AI provider for field extraction

Decided by the project owner on 2026-12-10: Google Gemini may be used as well as Anthropic.

- Chosen with `AI_PROVIDER` (`anthropic`, the default, or `gemini`) with `AI_API_KEY` and `AI_MODEL`.
- Both sit behind the same `AiExtractor` interface: the workspace AI switch, retries, output check
  and quote traceability apply to both.
- The Owner's consent notice names both providers (notice version `v2`).
- Synthetic documents only. A provider's free tier may use submitted text to improve its products;
  check the account's data terms before any real document is used.
