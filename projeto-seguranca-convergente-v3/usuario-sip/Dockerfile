FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends     baresip     netcat-openbsd     iputils-ping     && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY entrypoint.sh /app/entrypoint.sh
COPY enviar_dtmf.sh /app/enviar_dtmf.sh
RUN chmod +x /app/entrypoint.sh /app/enviar_dtmf.sh

CMD ["/app/entrypoint.sh"]
