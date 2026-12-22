---
name: frontend-integration-doc
description: Use when asked for a frontend integration doc, API handoff, or client contract from a backend repository.
---

# Frontend integration doc

Document only the contracts the backend actually knows to be true. Write a backend contract reference, not a UI spec or integration tutorial. Scale the document to the change: one endpoint gets one short page, with no padding.

## Verify in code first

Trace the real request path before writing: routes and gateway config, middleware (auth, permissions, tenant context, rate limits), request validators, response serializers or DTOs, and error handlers. Do not rely on DB schemas alone or trust existing docs without checking the handlers.

If a detail depends on runtime or deployment config not present in the repo (such as base URLs or env-configured limits), state that it is deployment-configured or omit it. Never guess.

## What to include

Cover what applies to the feature, and add other contract sections (such as realtime events, fixed enums, or changes to existing endpoints) only when the backend code actually introduces them:

- **Endpoint and access.** Method, path, auth mechanism, required permissions, and required context headers (such as tenant headers).
- **Request contract.** Exact parameter and field names, casing, types, validation rules, and whether fields are required, optional, nullable, or defaulted. Include a wire example when helpful.
- **Response contract.** Exact wire payloads by status code, noting optional fields that are omitted vs `null`, sort order, pagination, and derived or server-computed fields.
- **Errors.** HTTP status, machine-readable `code` (if any), and the exact condition that triggers it. Do not add a "Suggested UI action" column.
- **Rules and guarantees.** Non-obvious backend behavior that breaks clients: case sensitivity, non-reservation races, rate limits, immediate invalidation on rotate or permission changes, idempotency rules, one-time fields, cross-endpoint rejections, and multi-step sequences the backend enforces.

## What to exclude

- **UI design.** No screen names, navigation paths, widgets, modals, badges, copy, "Recommended UI flow", or "Screen checklist" sections.
- **Client implementation advice.** No debouncing, caching, state management, `localStorage`, routing, framework snippets, or "Frontend Obligations" sections.
- **Unverified external context.** Do not describe frontend app boundaries, client-side user objects, or other repos you cannot read.
- **Delivery noise.** No PR numbers, ticket IDs, local file paths, or test counts.
- **Backend internals and architecture.** Describe only the externally observable contract. Do not name gateways, proxies, Kong, microservices, internal hops or plugin configs, framework/library names or versions, DTO/middleware/guard names, database details, or internal service-to-service headers. If different layers produce different error bodies, document the observable response shapes without explaining the internal architecture behind them.

## Rewrite rule

When tempted to tell the frontend what to do, rewrite it as what the backend does:

- Instead of "Show the secret once in a modal and do not store it in `localStorage`", write "`secret` is returned only in the create and rotate responses. It is hashed server-side and cannot be retrieved again."
- Instead of "Confirm before rotating", write "Rotating replaces the secret in place; the previous secret stops working immediately."
- Instead of "Hide password reset and 2FA buttons for API-managed users", write "Password reset, email verification, and 2FA endpoints return `403 API_MANAGED_ACCOUNT` for users with `managedBy: 'API'`."
- Instead of "Debounce input so typing does not hit the rate limit", write "Rate limit is 10 requests per 60 seconds and is not guaranteed to be per end user."

## Final check

Before finishing, scan the draft and cut any sentence that:
1. Cannot be traced to backend code or config you read.
2. Prescribes UI, copy, or client-side architecture.
3. Restates a backend rule as an instruction to the frontend.
4. Exposes internal backend components, architecture, or implementation details that clients never interact with.
