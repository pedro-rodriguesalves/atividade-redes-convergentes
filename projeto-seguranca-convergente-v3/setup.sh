#!/usr/bin/env bash
set -e

echo "=================================================================="
echo " Preparando ambiente v3: Seguranca Residencial + Telemetria + VoIP"
echo "=================================================================="

# 1. Criar diretorios compartilhados para volumes Docker
mkdir -p mosquitto/config mosquitto/data mosquitto/log
mkdir -p homeassistant
mkdir -p asterisk/config
mkdir -p tts-bridge
mkdir -p usuario-sip
mkdir -p shared/sounds shared/outgoing shared/ura_eventos shared/logs_chamadas

# 2. Garantir permissoes nos volumes compartilhados e configs do Asterisk
chmod -R 777 shared
chmod 755 asterisk asterisk/config
chmod 644 asterisk/config/*.conf

# 3. Gerar arquivo de senha encriptada do Mosquitto (usuario: seguranca / senha: redes2026)
echo "[*] Gerando credenciais MQTT..."
docker run --rm -v "$(pwd)/mosquitto/config:/mosquitto/config" eclipse-mosquitto:2.0   mosquitto_passwd -b -c /mosquitto/config/pwfile seguranca redes2026

# 4. Ajustar proprietario UID 1883 (Mosquitto) sem precisar de sudo interativo
docker run --rm -v "$(pwd)/mosquitto:/mosquitto" alpine:3.19   sh -c "chown -R 1883:1883 /mosquitto/data /mosquitto/log /mosquitto/config/pwfile && chmod 644 /mosquitto/config/mosquitto.conf /mosquitto/config/pwfile"

# 5. Permissoes de execucao nos scripts dos clientes SIP
chmod +x usuario-sip/entrypoint.sh usuario-sip/enviar_dtmf.sh

echo "[OK] Ambiente v3 preparado com sucesso!"
echo "Agora execute: docker compose up -d --build"
