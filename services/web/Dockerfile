FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# This nginx runs without the rights of root.
FROM nginxinc/nginx-unprivileged:alpine
USER root
# Holes in the operating system are repaired every day, but this image is built less often.
RUN apk upgrade --no-cache
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
