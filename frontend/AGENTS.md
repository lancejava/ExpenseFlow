# Frontend Guide

The frontend is a mobile-first Next.js App Router application responsible for user-facing workflows, not domain decision-making.

## Frontend Rules

- The design source of truth is `Premium Expense Management App.zip` when touching layout or visuals. Port its intent into Next.js; do not embed a separate router inside the app.
- Use Tailwind CSS for styling and preserve the premium minimalist visual direction from the design bundle.
- Keep business rules and canonical normalization out of React components.
- Prefer server-backed mutations over client-only state machines for important records.
- Use typed contracts from `packages/contracts` for API calls and local feature models.
- Keep route segments focused on navigation and composition; move screen behavior into `features/`.
- Prefer small presentational components with clear props over large page-level components, but preserve readability when a screen needs a cohesive layout file.
- Keep forms explicit and predictable; surface validation and confidence issues clearly.
- Design for mobile-first review and correction flows without degrading desktop usability.
- Avoid global state unless shared cross-route behavior clearly justifies it.
- Do not embed money or date parsing rules in UI widgets.
- Keep the app PWA-ready: metadata, manifest, and install-safe structure should remain intact.

## Structure

- `app/`: route composition, metadata, and layouts.
- `features/`: screen implementations and product-area modules.
- `components/`: shared presentational building blocks and UI primitives.
- `lib/api/`: typed API client and endpoint helpers.
- `lib/validation/`: frontend-only validation helpers that complement, but never replace, backend validation.
- `tests/`: UI and integration coverage.

## Completion Standards

- Run `npm run lint --workspace frontend`.
- Run `npm run typecheck --workspace frontend`.
- Run `npm run test --workspace frontend`.
- Run `npm run build --workspace frontend`.
