import os
import time
import json
import random
import shutil
import subprocess
import threading
import paho.mqtt.client as mqtt
from gtts import gTTS

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "seguranca")
MQTT_PASS = os.getenv("MQTT_PASS", "redes2026")

SOUNDS_DIR = "/var/lib/asterisk/sounds/custom"
OUTGOING_DIR = "/var/spool/asterisk/outgoing"
URA_EVENT_FILE = "/shared/ura_eventos/resposta.txt"

os.makedirs(SOUNDS_DIR, exist_ok=True)
os.makedirs(OUTGOING_DIR, exist_ok=True)
os.makedirs(os.path.dirname(URA_EVENT_FILE), exist_ok=True)

# Estado ambiental base (pode ser alternado pelo dashboard entre 'normal' e 'calor')
clima_modo = "normal"
ultimo_disparo_nivel = {"nivel": 0, "ts": 0.0}


def gerar_audio_wav(texto: str, nome_arquivo_sem_ext: str):
    """
    Gera audio em Portugues via gTTS (online) com fallback automatico para
    espeak-ng (offline) e converte para WAV 8kHz Mono 16-bit (padrao Asterisk).
    """
    tmp_mp3 = f"/tmp/{nome_arquivo_sem_ext}.mp3"
    tmp_raw_wav = f"/tmp/{nome_arquivo_sem_ext}_raw.wav"
    final_wav = os.path.join(SOUNDS_DIR, f"{nome_arquivo_sem_ext}.wav")

    try:
        tts = gTTS(text=texto, lang="pt", tld="com.br")
        tts.save(tmp_mp3)
        subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_mp3, "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le", final_wav],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        print(f"[TTS-ONLINE] Audio gerado com sucesso: {final_wav}")
    except Exception as e:
        print(f"[TTS-OFFLINE-FALLBACK] Sem internet ou erro gTTS ({e}). Usando espeak-ng...")
        subprocess.run(
            ["espeak-ng", "-v", "pt-br", "-s", "145", "-w", tmp_raw_wav, texto],
            check=True
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_raw_wav, "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le", final_wav],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        print(f"[TTS-OFFLINE] Audio gerado localmente: {final_wav}")


def disparar_call_file(canal: str, contexto: str, caller_id: str, prefixo_nome: str):
    """
    Cria um Asterisk Call File de forma atomica (/tmp -> /var/spool/asterisk/outgoing).
    """
    nome_call = f"{prefixo_nome}_{int(time.time())}.call"
    tmp_path = os.path.join("/tmp", nome_call)
    dest_path = os.path.join(OUTGOING_DIR, nome_call)

    conteudo = (
        f"Channel: {canal}\n"
        f"CallerID: {caller_id}\n"
        f"MaxRetries: 0\n"
        f"WaitTime: 25\n"
        f"Context: {contexto}\n"
        f"Extension: s\n"
        f"Priority: 1\n"
    )
    with open(tmp_path, "w") as f:
        f.write(conteudo)

    os.chmod(tmp_path, 0o666)
    shutil.move(tmp_path, dest_path)
    print(f"[ASTERISK-CALL] Chamada disparada -> Canal: {canal} | Contexto: {contexto}")


def preparar_audios_estaticos_ura():
    print("[INIT] Gerando mensagens de voz padrao da URA...")
    gerar_audio_wav(
        "Opcao 1 confirmada. Conectando audio bidirecional com o alto falante externo.",
        "ura_opcao1"
    )
    gerar_audio_wav(
        "Opcao 2 confirmada. Sirene maxima e travamento total de acessos mantidos.",
        "ura_opcao2"
    )
    gerar_audio_wav(
        "Opcao 3 confirmada. Falso alarme registrado. Retornando o sistema ao nivel zero normal.",
        "ura_opcao3"
    )


def publicar_telemetria_ambiental(client: mqtt.Client):
    """
    Publica continuamente leituras realistas de Temperatura (C), Umidade (%) e
    Pressao Atmosferica (hPa) nos topicos MQTT consumidos pelos Gauges e Graficos.
    """
    global clima_modo
    while True:
        try:
            if clima_modo == "calor":
                temp = round(47.5 + random.uniform(-0.6, 0.8), 1)
                umid = round(30.0 + random.uniform(-1.5, 1.5), 1)
                pres = round(1006.2 + random.uniform(-0.4, 0.4), 1)
            else:
                temp = round(26.5 + random.uniform(-0.4, 0.4), 1)
                umid = round(68.0 + random.uniform(-1.0, 1.0), 1)
                pres = round(1013.2 + random.uniform(-0.3, 0.3), 1)

            client.publish("seguranca/ambiente/temperatura", str(temp), retain=True)
            client.publish("seguranca/ambiente/umidade", str(umid), retain=True)
            client.publish("seguranca/ambiente/pressao", str(pres), retain=True)
            client.publish(
                "seguranca/ambiente/telemetria",
                json.dumps({"temperatura": temp, "umidade": umid, "pressao": pres, "modo": clima_modo}),
                retain=True
            )
        except Exception as err:
            print(f"[ERRO TELEMETRIA AMBIENTAL] {err}")
        time.sleep(5)


def monitorar_respostas_ura(client: mqtt.Client):
    """
    Observa respostas DTMF gravadas pelo dialplan do Asterisk e publica no MQTT
    para atualizar o Home Assistant em tempo real.
    """
    while True:
        if os.path.exists(URA_EVENT_FILE):
            try:
                with open(URA_EVENT_FILE, "r") as f:
                    digito = f.read().strip()
                os.remove(URA_EVENT_FILE)
                if digito:
                    print(f"[URA -> MQTT] Proprietario digitou tecla '{digito}'. Publicando no Home Assistant...")
                    client.publish("seguranca/ura/resposta", digito)
            except Exception as err:
                print(f"[ERRO URA] {err}")
        time.sleep(0.5)


def on_connect(client, userdata, flags, rc):
    print(f"[MQTT] Conectado ao broker {MQTT_HOST}:{MQTT_PORT} (codigo={rc})")
    client.subscribe("seguranca/alerta")
    client.subscribe("seguranca/ambiente/comando")


def on_message(client, userdata, msg):
    global clima_modo, ultimo_disparo_nivel
    try:
        if msg.topic == "seguranca/ambiente/comando":
            cmd = msg.payload.decode("utf-8").strip().lower()
            if cmd in ("normal", "calor"):
                clima_modo = cmd
                print(f"[AMBIENTE] Modo climatico alterado para: {clima_modo.upper()}")
            return

        dados = json.loads(msg.payload.decode("utf-8"))
        nivel = int(dados.get("nivel", 0))
        local = dados.get("local", "area monitorada")

        # Evita disparos duplicados se o botao for clicado duas vezes em menos de 3s
        agora = time.time()
        if nivel in (2, 3) and ultimo_disparo_nivel["nivel"] == nivel and (agora - ultimo_disparo_nivel["ts"]) < 3.0:
            print(f"[DEBOUNCE] Ignorando clique duplicado no Nivel {nivel}.")
            return
        ultimo_disparo_nivel = {"nivel": nivel, "ts": agora}

        print(f"\n[EVENTO RECEBIDO] Nivel={nivel} | Local='{local}'")

        if nivel == 2:
            msg_falante = (
                f"Atencao! Presenca humana detectada em {local}. "
                "Esta residencia possui monitoramento inteligente ativo. Por favor, afaste-se."
            )
            gerar_audio_wav(msg_falante, "altofalante_alerta")

            msg_ura_prep = (
                f"Alerta de seguranca residencial. Invasao confirmada em {local}. "
                "Digite 1 para falar no alto falante, 2 para manter sirene maxima, ou 3 para falso alarme."
            )
            gerar_audio_wav(msg_ura_prep, "ura_alerta")

            disparar_call_file("PJSIP/1002", "dissuasao-altofalante", '"Aviso Perimetral" <9002>', "nivel2_falante")

        elif nivel == 3:
            msg_falante_critico = (
                f"Atencao! Invasao confirmada em {local}. "
                "Sua imagem ja foi gravada e transmitida. A policia e o proprietario foram acionados. "
                "Evacue o imovel imediatamente!"
            )
            msg_ura_critico = (
                f"Atencao proprietario! Invasao confirmada em {local}. "
                "Pressione 1 para falar ao vivo no alto falante externo. "
                "Pressione 2 para reforcar sirene e travas. "
                "Pressione 3 para cancelar por falso alarme."
            )
            gerar_audio_wav(msg_falante_critico, "altofalante_alerta")
            gerar_audio_wav(msg_ura_critico, "ura_alerta")

            disparar_call_file("PJSIP/1002", "dissuasao-altofalante", '"DISSUASAO MAXIMA" <9002>', "nivel3_falante")
            time.sleep(1)
            disparar_call_file("PJSIP/1001", "ura-proprietario", '"EMERGENCIA CASA" <9001>', "nivel3_ura")

    except Exception as e:
        print(f"[ERRO PROCESSAMENTO] {e}")


if __name__ == "__main__":
    preparar_audios_estaticos_ura()
    client = mqtt.Client()
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_message = on_message

    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, 60)
            break
        except Exception:
            print("[MQTT] Aguardando broker Mosquitto iniciar...")
            time.sleep(2)

    threading.Thread(target=monitorar_respostas_ura, args=(client,), daemon=True).start()
    threading.Thread(target=publicar_telemetria_ambiental, args=(client,), daemon=True).start()

    client.loop_forever()
