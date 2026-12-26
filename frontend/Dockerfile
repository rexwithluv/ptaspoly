# syntax=docker/dockerfile:1
# static files are the same for every CPU: build them natively, once
FROM --platform=$BUILDPLATFORM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG BASE_PATH=
# the app's name everywhere in the interface (keep it equal to PTASPOLY_APP_NAME on the backend)
ARG APP_NAME=PtasPoly
# version shown in the footer (v1.2.3 for releases, sha-xxxxxxx otherwise)
ARG VERSION=dev
# where it is served, for the card of a shared link (empty: the address in vite.config.ts)
ARG SITE_URL=
ENV BASE_PATH=${BASE_PATH} PUBLIC_APP_NAME=${APP_NAME} PUBLIC_APP_VERSION=${VERSION} PUBLIC_SITE_URL=${SITE_URL}
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.31-alpine
# the base image can lag behind Alpine's security fixes (Trivy stops the release on a critical one
# with a fix): take them when building
USER 0
RUN apk upgrade --no-cache
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html
EXPOSE 8080
USER 101
