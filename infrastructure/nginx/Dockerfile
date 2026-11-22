FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY infrastructure/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY apps/web/dist /usr/share/nginx/html
