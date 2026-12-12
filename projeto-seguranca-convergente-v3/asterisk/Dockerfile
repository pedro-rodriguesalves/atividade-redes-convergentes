FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends     asterisk     asterisk-core-sounds-en-wav     sox     && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /var/lib/asterisk/sounds/custom              /var/spool/asterisk/outgoing              /var/run/asterisk              /var/log/asterisk              /shared/ura_eventos     && chown -R asterisk:asterisk /var/lib/asterisk /var/spool/asterisk /var/log/asterisk /var/run/asterisk /shared/ura_eventos

EXPOSE 5060/udp 5060/tcp 10000-10020/udp

CMD ["/usr/sbin/asterisk", "-f", "-vvv", "-U", "asterisk", "-G", "asterisk"]
