FROM node:24-alpine AS build
WORKDIR /app
# The image has no config.toml: the base path comes from the environment, in the build too (vite.config.js reads it).
ENV CONSOLIDADO=/data/consolidado.sqlite3
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# The dashboard's server reads the consolidated base where it is: mount it, e.g.
#   docker run -p 4173:4173 -v /caminho/data:/data:ro painel
FROM node:24-alpine
WORKDIR /app
ENV CONSOLIDADO=/data/consolidado.sqlite3
COPY --from=build /app/package.json /app/package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY --from=build /app/dist ./dist
COPY --from=build /app/server ./server
COPY --from=build /app/src/analytics/formatters.js ./src/analytics/formatters.js
EXPOSE 4173
CMD ["node", "server/start.js"]
