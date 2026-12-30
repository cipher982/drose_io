FROM oven/bun:1 AS base
WORKDIR /app

# The base image lags Debian's security updates
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Copy package files
COPY package.json bun.lock ./

# Runtime dependencies only; the rest is for local scripts
RUN bun install --frozen-lockfile --production

# Copy source code and scripts
COPY server ./server
COPY public ./public
COPY templates ./templates
COPY content ./content
COPY scripts ./scripts

# Create data directories for persistence
RUN mkdir -p /app/data/visitors /app/data/pepper-logs

# Expose port
EXPOSE 3000

# Templates render at runtime, so analytics env vars are available at render time
CMD ["bun", "run", "start"]
