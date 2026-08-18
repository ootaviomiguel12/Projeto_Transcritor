import os
import queue
import threading
from datetime import datetime

import soundfile as sf


class SessionStorage:
    def __init__(self, frequencia):
        self.frequencia = frequencia

        os.makedirs(
            "transcricoes",
            exist_ok=True
        )

        os.makedirs(
            "gravacoes",
            exist_ok=True
        )

        inicio = datetime.now()

        nome = inicio.strftime(
            "%Y-%m-%d_%H-%M-%S"
        )

        self.arquivo_transcricao = os.path.join(
            "transcricoes",
            f"aula_{nome}.txt"
        )

        self.arquivo_audio = os.path.join(
            "gravacoes",
            f"aula_{nome}.wav"
        )

        self._criar_transcricao(inicio)

        self.audio_file = sf.SoundFile(
            self.arquivo_audio,
            mode="w",
            samplerate=frequencia,
            channels=1,
            subtype="PCM_16"
        )

        self.fila_audio = queue.Queue()

        self.encerrar_audio = threading.Event()

        self.thread_audio = threading.Thread(
            target=self._worker_audio,
            name="GravacaoAudio"
        )

        self.thread_audio.start()

    def _criar_transcricao(self, inicio):
        with open(
            self.arquivo_transcricao,
            "w",
            encoding="utf-8"
        ) as arquivo:

            arquivo.write(
                "TRANSCRIÇÃO DA AULA\n"
            )

            arquivo.write(
                f"Início: "
                f"{inicio.strftime('%d/%m/%Y %H:%M:%S')}\n"
            )

            arquivo.write(
                "=" * 60 + "\n\n"
            )

    def salvar_audio(self, frame):
        # Apenas coloca na fila.
        # O callback do microfone continua rápido.
        self.fila_audio.put(
            frame.copy()
        )

    def _worker_audio(self):
        while (
            not self.encerrar_audio.is_set()
            or not self.fila_audio.empty()
        ):
            try:
                frame = self.fila_audio.get(
                    timeout=0.5
                )

            except queue.Empty:
                continue

            self.audio_file.write(frame)

            self.fila_audio.task_done()

    def salvar_transcricao(
        self,
        timestamp,
        texto
    ):
        with open(
            self.arquivo_transcricao,
            "a",
            encoding="utf-8"
        ) as arquivo:

            arquivo.write(
                f"[{timestamp}] {texto}\n"
            )

            arquivo.flush()

    def fechar(self):
        self.encerrar_audio.set()

        self.thread_audio.join()

        self.audio_file.flush()
        self.audio_file.close()