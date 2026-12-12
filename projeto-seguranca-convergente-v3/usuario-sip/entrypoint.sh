#!/usr/bin/env bash
set -e

SIP_USER="${SIP_USER:-1001}"
SIP_PASS="${SIP_PASS:-senha1001}"
SIP_DOMAIN="${SIP_DOMAIN:-asterisk}"
NOME_PERFIL="${NOME_PERFIL:-Proprietario_Ficticio}"

MOD_PATH=$(dirname "$(find /usr -name 'g711.so' 2>/dev/null | head -n 1)")

mkdir -p /root/.baresip /var/log/usuario-sip

# Sintaxe validada Baresip v1.0+ com auth_pass separado e auto-atendimento
cat <<ACC > /root/.baresip/accounts
"${NOME_PERFIL}" <sip:${SIP_USER}@${SIP_DOMAIN};transport=udp>;auth_pass=${SIP_PASS};answermode=auto;regint=60
ACC

cat <<CFG > /root/.baresip/config
poll_method             epoll
sip_listen              0.0.0.0:5060
sip_trans_def           udp
call_local_timeout      120
call_max_calls          4
audio_player            aufile,/var/log/usuario-sip/${NOME_PERFIL}_ultima_chamada.wav
audio_source            null,null
audio_alert             null,null
ausrc_srate             8000
auplay_srate            8000
ausrc_channels          1
auplay_channels         1
cons_listen             0.0.0.0:5555
module_path             ${MOD_PATH}
module                  stdio.so
module                  null.so
module                  cons.so
module                  g711.so
module                  aufile.so
module                  account.so
module                  contact.so
module                  menu.so
CFG

echo "=================================================================="
echo " [CLIENTE SIP FICTICIO INICIADO]"
echo " Perfil  : ${NOME_PERFIL}"
echo " Ramal   : ${SIP_USER}@${SIP_DOMAIN}"
echo " Modulos : ${MOD_PATH}"
echo "=================================================================="

exec baresip -f /root/.baresip
