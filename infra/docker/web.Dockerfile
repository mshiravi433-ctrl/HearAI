# ---- deps
FROM node:22-alpine AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared/package.json packages/shared/
RUN npm ci --workspace apps/web --include-workspace-root

# ---- build
FROM node:22-alpine AS build
WORKDIR /repo
COPY --from=deps /repo/node_modules ./node_modules
COPY package.json ./
COPY apps/web ./apps/web
COPY packages ./packages
RUN npm run build -w apps/web

# ---- runtime
FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /repo/apps/web/.next-build/standalone ./
COPY --from=build /repo/apps/web/.next-build/static ./apps/web/.next-build/static
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
