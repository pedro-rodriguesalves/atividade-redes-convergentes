#!/usr/bin/env bash
# Envia digito DTMF (1, 2 ou 3) durante uma chamada ativa na URA do Asterisk
TECLA="$1"

if [[ ! "$TECLA" =~ ^[1-3]$ ]]; then
  echo "Uso: $0 <1|2|3>"
  echo "  1 -> Falar ao vivo no alto-falante externo"
  echo "  2 -> Reforcar sirene e travamento maximo"
  echo "  3 -> Cancelar alarme (falso positivo -> Nivel 0)"
  exit 1
fi

STATUS_CHAMADA=$(printf "/listcalls\n" | nc -w 1 127.0.0.1 5555 2>/dev/null || true)

if ! echo "$STATUS_CHAMADA" | grep -qi "ESTABLISHED"; then
  echo "[AVISO] Nenhuma chamada ativa no momento! Dispare o Nivel 3 no Home Assistant e rode este comando durante a ligacao."
  exit 1
fi

echo "[DTMF] Enviando tecla '${TECLA}' na chamada ativa da URA..."
printf "%s\n" "${TECLA}" | nc -w 1 127.0.0.1 5555 >/dev/null
echo "[OK] Tecla '${TECLA}' transmitida via RTP/SIP!"
