FROM node:22-slim AS base

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app

FROM base AS dependencies

COPY pals-draft-admin/package.json pals-draft-admin/package-lock.json ./
RUN npm ci

FROM dependencies AS development

COPY pals-draft-admin/ .

EXPOSE 3001

CMD ["npm", "run", "dev", "--", "--hostname", "0.0.0.0"]

FROM base AS builder

COPY --from=dependencies /app/node_modules ./node_modules
COPY pals-draft-admin/ .
RUN npm run build

FROM node:22-slim AS production

ENV HOSTNAME=0.0.0.0 \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production \
    PORT=3001

WORKDIR /app

COPY --from=builder --chown=node:node /app/.next/standalone ./
COPY --from=builder --chown=node:node /app/.next/static ./.next/static

USER node

EXPOSE 3001

CMD ["node", "server.js"]
