FROM node:22-alpine AS builder

RUN corepack enable && corepack prepare pnpm@10 --activate

WORKDIR /web

COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY web/ ./
RUN pnpm build


FROM nginx:1.27-alpine AS runtime

COPY deploy/web/nginx.conf.template /etc/nginx/templates/default.conf.template

ENV PORT="8080" \
    API_UPSTREAM_URL="http://api:8000" \
    NGINX_ENVSUBST_FILTER="^(PORT|API_UPSTREAM_URL)$"

COPY --from=builder /web/dist /usr/share/nginx/html

EXPOSE 8080
