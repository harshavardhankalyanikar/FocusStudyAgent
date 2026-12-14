# FocusStudyAgent Node.js Express Gateway & Static Frontend
FROM node:22-alpine

ENV NODE_ENV=production

WORKDIR /app/node_server

# Install production Node dependencies only
COPY node_server/package*.json ./
RUN npm ci --omit=dev

# Copy Express Gateway and static Vanilla JS Frontend
COPY node_server/src/ ./src/
COPY frontend/ /app/frontend/

USER node

EXPOSE 3000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"

CMD ["node", "src/server.js"]
