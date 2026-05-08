# ── Stage 1: build React PWA ─────────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /app

# Install pnpm
RUN corepack enable && corepack prepare pnpm@latest --activate

# Copy workspace manifests first for layer caching
COPY pnpm-workspace.yaml ../pnpm-workspace.yaml
COPY package.json ../package.json
COPY web/package.json ./package.json

RUN pnpm install --frozen-lockfile

COPY web/ ./

# VITE_API_URL is baked at build time; override via --build-arg
ARG VITE_API_URL=https://api.restauro.app
ENV VITE_API_URL=$VITE_API_URL

RUN pnpm build

# ── Stage 2: serve with nginx ─────────────────────────────────────────────────
FROM nginx:1.25-alpine AS runtime

# Remove default nginx site
RUN rm /etc/nginx/conf.d/default.conf

COPY --from=builder /app/dist /usr/share/nginx/html

# SPA routing: all paths → index.html
RUN printf 'server {\n\
  listen 80;\n\
  root /usr/share/nginx/html;\n\
  index index.html;\n\
  location / {\n\
    try_files $uri $uri/ /index.html;\n\
  }\n\
  gzip on;\n\
  gzip_types text/plain text/css application/json application/javascript;\n\
}\n' > /etc/nginx/conf.d/restauro.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
