# ---- Stage 1: Clone the cd-uploader repository ----
FROM alpine/git AS clone-cd-uploader

ARG REPO_BRANCH=main

RUN git clone --branch "${REPO_BRANCH}" --single-branch https://github.com/aminelazz/cd-uploader.git /cd-uploader

# ---- Stage 2: Build the final image ----
FROM python:3.10-alpine3.22

# Runtime ENV variables
ENV DISCORD_TOKEN=
ENV APP_ID=
ENV BUZZHEAVIER_TOKEN=
ENV RCLONE_CONF_PATH=/cd-uploader/rclone.conf
ENV RCLONE_REMOTE=
ENV ARIA2_RPC_PORT=6800
ENV USERID=1000
ENV GROUPID=1000

# Build arguments
ARG ARIA2_RPC_HOST=http://localhost
ARG ARIA2_RPC_SECRET=YOUR_RPC_SECRET
ARG DATA_DIR=./data
ARG TEMP_DIR=./data/temp
ARG DOWNLOAD_DIR=./data/temp/downloads
ARG WORK_DIR=./data/temp/work
ARG ALLOWED_CHANNELS_FILE=./data/allowed_channels.json
ARG CONFIG_FILE=./data/config.json
ARG CURRENT_JOB_FILE=./data/current_job.json

# Install system dependencies (7zip handles .7z and .rar archives)
RUN apk add --no-cache aria2 mkvtoolnix rclone 7zip unzip su-exec

# Copy cd-uploader from the clone stage
COPY --from=clone-cd-uploader /cd-uploader /cd-uploader
COPY start.sh /cd-uploader/start.sh
RUN chmod +x /cd-uploader/start.sh

# Expose aria2 RPC port
EXPOSE 6800

WORKDIR /cd-uploader

# Populate default .env file (runtime environment variables take precedence)
RUN cat > .env <<EOF
DISCORD_TOKEN=${DISCORD_TOKEN}
APP_ID=${APP_ID}
BUZZHEAVIER_TOKEN=${BUZZHEAVIER_TOKEN}
RCLONE_CONF_PATH=${RCLONE_CONF_PATH}
RCLONE_REMOTE=${RCLONE_REMOTE}
ARIA2_RPC_HOST=${ARIA2_RPC_HOST}
ARIA2_RPC_PORT=${ARIA2_RPC_PORT}
ARIA2_RPC_SECRET=${ARIA2_RPC_SECRET}
DATA_DIR=${DATA_DIR}
TEMP_DIR=${TEMP_DIR}
DOWNLOAD_DIR=${DOWNLOAD_DIR}
WORK_DIR=${WORK_DIR}
ALLOWED_CHANNELS_FILE=${ALLOWED_CHANNELS_FILE}
CONFIG_FILE=${CONFIG_FILE}
CURRENT_JOB_FILE=${CURRENT_JOB_FILE}
EOF

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create entrypoint script to handle dynamic user creation
RUN cat > /entrypoint.sh <<'EOF'
#!/bin/sh
set -e

if ! getent group ${GROUPID} > /dev/null 2>&1; then
    addgroup -g ${GROUPID} cdgroup
else
    groupmod -g ${GROUPID} cdgroup 2>/dev/null || true
fi

if ! getent passwd ${USERID} > /dev/null 2>&1; then
    adduser -D -u ${USERID} -G cdgroup cduser
else
    usermod -u ${USERID} -g ${GROUPID} cduser 2>/dev/null || true
fi

chown -R cduser:cdgroup /cd-uploader

exec su-exec cduser "$@"
EOF
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD ["/cd-uploader/start.sh"]
