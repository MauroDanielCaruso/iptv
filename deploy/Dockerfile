FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends git openssh-client ca-certificates nodejs \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir requests "yt-dlp[default]" \
 && mkdir -p /root/.ssh && ssh-keyscan -t ed25519 github.com > /root/.ssh/known_hosts
COPY run.sh /run.sh
RUN chmod +x /run.sh
CMD ["/run.sh"]
