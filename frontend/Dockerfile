FROM node:22-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Baked into the browser bundle: calls go through this app's /api route.
ENV NEXT_PUBLIC_MIRADOR_API_URL=/api \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-slim

WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
USER node

EXPOSE 3000
# MIRADOR_API_URL (the private API address) is read at run time.
CMD ["node", "server.js"]
