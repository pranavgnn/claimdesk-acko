# ClaimDesk frontend

pnpm + Turborepo monorepo with shadcn/ui. Apps:

- `apps/customer-app` — customer-facing app (Vite, port 5173)
- `apps/ops-app` — ops-facing app (Vite, port 5174)
- `packages/ui` — shared shadcn/ui components (`@workspace/ui`)

## Adding components

To add components to your app, run the following command at the root of the
monorepo (shared components land in `packages/ui`):

```bash
pnpm dlx shadcn@latest add button -c apps/customer-app
pnpm dlx shadcn@latest add button -c apps/ops-app
```

This will place the ui components in the `packages/ui/src/components` directory.

## Using components

To use the components in your app, import them from the `ui` package.

```tsx
import { Button } from "@workspace/ui/components/button";
```
