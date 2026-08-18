import time
import whisper

from src.transcription.deduplication import (
    remover_repeticao
)


class WhisperService:
    def __init__(
        self,
        modelo="small",
        idioma="pt"
    ):
        print(
            "Carregando modelo Whisper..."
        )

        self.modelo = whisper.load_model(
            modelo
        )

        self.idioma = idioma

        self.ultimo_texto = ""

        print(
            "Modelo carregado com sucesso."
        )

    def resetar_contexto(self):
        self.ultimo_texto = ""

    def transcrever(self, audio):
        inicio = time.monotonic()

        resultado = self.modelo.transcribe(
            audio,
            language=self.idioma,
            fp16=False
        )

        tempo = (
            time.monotonic()
            - inicio
        )

        texto = resultado[
            "text"
        ].strip()

        if not texto:
            return "", tempo

        texto_limpo = remover_repeticao(
            self.ultimo_texto,
            texto
        )

        self.ultimo_texto = texto

        return texto_limpo, tempo