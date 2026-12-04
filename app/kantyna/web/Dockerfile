# syntax=docker/dockerfile:1

# wariant -otel: nginx z modułem ngx_otel_module (trace'y OTLP)
FROM nginxinc/nginx-unprivileged:1.30-alpine-otel
ARG APP_VERSION=0.0.0-dev
ARG APP_VARIANT=stable
ENV APP_VERSION=${APP_VERSION} \
    APP_VARIANT=${APP_VARIANT} \
    ORDERS_API_UPSTREAM=orders-api:8000 \
    OTEL_NGINX_TRACE=off \
    OTEL_NGINX_ENDPOINT=localhost:4317 \
    OTEL_SERVICE_NAME=web \
    NGINX_ENVSUBST_FILTER=^(ORDERS_API_|OTEL_) \
    NGINX_ENVSUBST_OUTPUT_DIR=/tmp
LABEL org.opencontainers.image.title="kantyna-web" \
      org.opencontainers.image.version="${APP_VERSION}"

COPY html/ /usr/share/nginx/html/
COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 8080
