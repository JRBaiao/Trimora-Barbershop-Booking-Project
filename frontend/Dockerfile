# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Dependencies (shared by every stage)
# ---------------------------------------------------------------------------
FROM node:24-alpine AS deps
WORKDIR /app
RUN chown node:node /app
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ---------------------------------------------------------------------------
# Development: Vite dev server with hot reload (see `docker compose watch`)
# ---------------------------------------------------------------------------
FROM deps AS dev
COPY --chown=node:node . .
EXPOSE 5173
CMD ["npm", "run", "dev"]

# ---------------------------------------------------------------------------
# Build: type-check and bundle the static site
# ---------------------------------------------------------------------------
FROM deps AS build
# The footer's "Staff login" link opens the admin at /${DJANGO_ADMIN_URL}.
# That makes the admin's path visible to every visitor: set
# STAFF_LOGIN_LINK=false to leave the link out.
ARG DJANGO_ADMIN_URL=admin/
ARG STAFF_LOGIN_LINK=true
COPY --chown=node:node . .
RUN if [ "$STAFF_LOGIN_LINK" = "true" ]; then \
        admin_path="${DJANGO_ADMIN_URL#/}"; \
        export VITE_STAFF_LOGIN_URL="/${admin_path%/}/"; \
    else \
        export VITE_STAFF_LOGIN_URL=""; \
    fi \
    && npm run build

# ---------------------------------------------------------------------------
# Production: unprivileged nginx serves the site and proxies the backend
# ---------------------------------------------------------------------------
FROM nginxinc/nginx-unprivileged:stable-alpine AS prod

# Rendered into /etc/nginx/conf.d/default.conf at start-up.
ENV BACKEND_UPSTREAM=backend:8000 \
    DJANGO_ADMIN_URL=admin/
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY nginx/snippets/ /etc/nginx/snippets/
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
