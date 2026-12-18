# Frontend

Next.js 16 (App Router, TypeScript) PWA, mobile first, Albanian first. Node 22 (`.nvmrc`).

## Design

The theme and layout come from [`@rbalukja15/ui-components`](https://www.npmjs.com/package/@rbalukja15/ui-components), the same kit vetapp runs on: MUI with the warm-paper and teal theme, Mona Sans, light/dark/system mode, and the `AppShell` (sidebar, sticky header, overlay menu on phones; its phone bottom bar comes with the second screen). Build screens from kit components (`PageHeader`, `Panel`, `ListRow`, `DataTable`, `StatTile`, …) before reaching for raw MUI, and change design tokens through `ThemeModeProvider`'s `overrides` in `src/components/AppShell.tsx` rather than restyling components one by one. Mona Sans is self-hosted with `next/font` (no runtime request to Google; `next build` itself downloads it from Google Fonts, so the build needs that access, in `frontend/Dockerfile` too) and handed to the theme through `--font-mona-sans`. The kit is pinned to an exact version: bump it on purpose.

## Run

```sh
cd frontend
npm ci
npm run dev                # http://localhost:3000
```

`next dev` forwards `/api/` to Django at `API_ORIGIN` (default `http://localhost:8000`; see `.env.example`), so run the backend too. Behind Caddy (`infra/`), `/api/` goes to Django before it reaches Next. `Dockerfile` builds the standalone server that `infra/docker-compose.yml` runs as `web`.

## Checks

```sh
npm run lint
npm run typecheck
npm test                   # Vitest, src/**/*.test.ts
npm run build
```

## Languages

`next-intl` with `sq` (default) and `en`. Messages are in `messages/{sq,en}.json`; keys are typed from `sq.json`, so a missing key fails the type check. The choice is kept in the `NEXT_LOCALE` cookie, not the URL, and switched from the sidebar.

## API client

`src/lib/api/client.ts` is an [`openapi-fetch`](https://openapi-ts.dev/openapi-fetch/) client typed from the backend's OpenAPI schema. After changing the API, regenerate both files and commit them:

```sh
cd backend && uv run python manage.py spectacular --file ../frontend/openapi.yaml   # needs the backend env vars
cd ../frontend && npm run api:types                                              # writes src/lib/api/schema.d.ts
```

## PWA

`src/app/manifest.ts` (in Albanian: browsers fetch the manifest without cookies, so it can't follow the in-app language) and icons in `public/icons/`, drawn from `public/logo/mark.svg`. Chrome no longer needs a service worker to install an app, so there is none yet; it comes with offline support.
