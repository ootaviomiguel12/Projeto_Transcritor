import queue
import threading

import numpy as np
import sounddevice as sd


class AudioRecorder:
    def __init__(
        self,
        frequencia=16000,
        duracao_bloco=5,
        overlap_segundos=1,
        microfone=1
    ):
        self.frequencia = frequencia
        self.duracao_bloco = duracao_bloco
        self.overlap_segundos = overlap_segundos
        self.microfone = microfone

        self.amostras_bloco = (
            frequencia * duracao_bloco
        )

        self.amostras_overlap = (
            frequencia * overlap_segundos
        )

        self.passo = (
            self.amostras_bloco
            - self.amostras_overlap
        )

        self.fila_frames = queue.Queue()
        self.fila_blocos = queue.Queue()

        self.encerrar = threading.Event()
        self.pausado = threading.Event()

        self.amostras_processadas = 0

        self.on_audio_frame = None

        self.stream = None
        self.thread_buffer = None

    def _callback(
        self,
        indata,
        frames,
        time_info,
        status
    ):
        if status:
            print(
                f"⚠️ Problema no áudio: {status}"
            )

        # Durante a pausa, ignoramos o áudio.
        if self.pausado.is_set():
            return

        frame = indata.copy()

        # Vai para o buffer usado pelo Whisper.
        self.fila_frames.put(frame)

        # Também pode ser enviado para a gravação.
        if self.on_audio_frame:
            self.on_audio_frame(frame)

    def _montar_blocos(self):
        buffer = np.array(
            [],
            dtype=np.float32
        )

        while (
            not self.encerrar.is_set()
            or not self.fila_frames.empty()
        ):
            try:
                frame = self.fila_frames.get(
                    timeout=0.5
                )

            except queue.Empty:
                continue

            buffer = np.concatenate(
                (
                    buffer,
                    frame.flatten()
                )
            )

            while (
                len(buffer)
                >= self.amostras_bloco
            ):
                bloco = buffer[
                    :self.amostras_bloco
                ].copy()

                inicio_bloco = (
                    self.amostras_processadas
                    / self.frequencia
                )

                self.fila_blocos.put(
                    (
                        bloco,
                        inicio_bloco
                    )
                )

                buffer = buffer[
                    self.passo:
                ]

                self.amostras_processadas += (
                    self.passo
                )

            self.fila_frames.task_done()

    def iniciar(self):
        self.encerrar.clear()
        self.pausado.clear()

        self.thread_buffer = threading.Thread(
            target=self._montar_blocos,
            name="BufferAudio"
        )

        self.thread_buffer.start()

        self.stream = sd.InputStream(
            samplerate=self.frequencia,
            channels=1,
            dtype="float32",
            device=self.microfone,
            callback=self._callback
        )

        self.stream.start()

    def pausar(self):
        self.pausado.set()

    def retomar(self):
        self.pausado.clear()

    def esta_pausado(self):
        return self.pausado.is_set()

    def parar(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        self.encerrar.set()

        if self.thread_buffer is not None:
            self.thread_buffer.join()

            self.thread_buffer = None