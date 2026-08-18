import queue
import threading
import tkinter as tk

from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from tkinter import messagebox

from src.audio.recorder import AudioRecorder
from src.storage.session_storage import SessionStorage
from src.transcription.whisper_service import WhisperService


FREQUENCIA = 16000
DURACAO_BLOCO = 5
OVERLAP = 1
MICROFONE = 1


def formatar_timestamp(segundos):
    horas = int(
        segundos // 3600
    )

    minutos = int(
        (segundos % 3600) // 60
    )

    segundos = int(
        segundos % 60
    )

    return (
        f"{horas:02d}:"
        f"{minutos:02d}:"
        f"{segundos:02d}"
    )


class TranscritorApp:
    def __init__(self, root):
        self.root = root

        self.root.title(
            "Transcritor de Aulas"
        )

        self.root.geometry(
            "900x650"
        )

        self.root.minsize(
            700,
            500
        )

        # ----------------------------------------
        # Estado da aplicação
        # ----------------------------------------

        self.storage = None
        self.recorder = None
        self.whisper_service = None

        self.thread_transcricao = None

        self.encerrar_transcricao = (
            threading.Event()
        )

        self.fila_ui = queue.Queue()

        self.aula_ativa = False
        self.aula_pausada = False

        self.modelo_pronto = False

        # ----------------------------------------
        # Interface
        # ----------------------------------------

        self._criar_interface()

        # Atualizações vindas das threads
        self.root.after(
            100,
            self._processar_fila_ui
        )

        # Carregamos Whisper em background
        self._carregar_whisper()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._ao_fechar_janela
        )

    # ========================================================
    # INTERFACE
    # ========================================================

    def _criar_interface(self):
        frame_principal = ttk.Frame(
            self.root,
            padding=20
        )

        frame_principal.pack(
            fill="both",
            expand=True
        )

        titulo = ttk.Label(
            frame_principal,
            text="Transcritor de Aulas",
            font=(
                "Segoe UI",
                22,
                "bold"
            )
        )

        titulo.pack(
            pady=(0, 10)
        )

        self.label_status = ttk.Label(
            frame_principal,
            text="Carregando modelo Whisper...",
            font=(
                "Segoe UI",
                11
            )
        )

        self.label_status.pack(
            pady=(0, 15)
        )

        # ----------------------------------------
        # Botões
        # ----------------------------------------

        frame_botoes = ttk.Frame(
            frame_principal
        )

        frame_botoes.pack(
            pady=(0, 20)
        )

        self.botao_iniciar = ttk.Button(
            frame_botoes,
            text="▶ Iniciar aula",
            command=self.iniciar_aula,
            state="disabled"
        )

        self.botao_iniciar.grid(
            row=0,
            column=0,
            padx=5
        )

        self.botao_pausar = ttk.Button(
            frame_botoes,
            text="⏸ Pausar",
            command=self.alternar_pausa,
            state="disabled"
        )

        self.botao_pausar.grid(
            row=0,
            column=1,
            padx=5
        )

        self.botao_finalizar = ttk.Button(
            frame_botoes,
            text="■ Finalizar",
            command=self.finalizar_aula,
            state="disabled"
        )

        self.botao_finalizar.grid(
            row=0,
            column=2,
            padx=5
        )

        # ----------------------------------------
        # Título da transcrição
        # ----------------------------------------

        label_transcricao = ttk.Label(
            frame_principal,
            text="Transcrição ao vivo",
            font=(
                "Segoe UI",
                12,
                "bold"
            )
        )

        label_transcricao.pack(
            anchor="w",
            pady=(0, 5)
        )

        # ----------------------------------------
        # Área de texto
        # ----------------------------------------

        self.texto_transcricao = (
            ScrolledText(
                frame_principal,
                wrap=tk.WORD,
                font=(
                    "Consolas",
                    11
                ),
                state="disabled"
            )
        )

        self.texto_transcricao.pack(
            fill="both",
            expand=True
        )

    # ========================================================
    # WHISPER
    # ========================================================

    def _carregar_whisper(self):
        def carregar():
            try:
                self.whisper_service = (
                    WhisperService(
                        modelo="small",
                        idioma="pt"
                    )
                )

                self.modelo_pronto = True

                self.fila_ui.put(
                    (
                        "modelo_pronto",
                        None
                    )
                )

            except Exception as erro:
                self.fila_ui.put(
                    (
                        "erro",
                        f"Erro ao carregar Whisper:\n{erro}"
                    )
                )

        threading.Thread(
            target=carregar,
            daemon=True
        ).start()

    # ========================================================
    # INICIAR
    # ========================================================

    def iniciar_aula(self):
        if not self.modelo_pronto:
            return

        if self.aula_ativa:
            return

        try:
            self.texto_transcricao.configure(
                state="normal"
            )

            self.texto_transcricao.delete(
                "1.0",
                tk.END
            )

            self.texto_transcricao.configure(
                state="disabled"
            )

            self.whisper_service.resetar_contexto()

            self.storage = SessionStorage(
                FREQUENCIA
            )

            self.recorder = AudioRecorder(
                frequencia=FREQUENCIA,
                duracao_bloco=DURACAO_BLOCO,
                overlap_segundos=OVERLAP,
                microfone=MICROFONE
            )

            # Cada frame capturado também
            # será salvo no WAV.
            self.recorder.on_audio_frame = (
                self.storage.salvar_audio
            )

            self.encerrar_transcricao.clear()

            self.thread_transcricao = (
                threading.Thread(
                    target=self._worker_transcricao,
                    name="WhisperWorker"
                )
            )

            self.thread_transcricao.start()

            self.recorder.iniciar()

            self.aula_ativa = True
            self.aula_pausada = False

            self.label_status.configure(
                text="● Gravando"
            )

            self.botao_iniciar.configure(
                state="disabled"
            )

            self.botao_pausar.configure(
                state="normal",
                text="⏸ Pausar"
            )

            self.botao_finalizar.configure(
                state="normal"
            )

        except Exception as erro:
            messagebox.showerror(
                "Erro",
                f"Não foi possível iniciar:\n{erro}"
            )

    # ========================================================
    # PAUSAR / RETOMAR
    # ========================================================

    def alternar_pausa(self):
        if not self.aula_ativa:
            return

        if not self.aula_pausada:
            self.recorder.pausar()

            self.aula_pausada = True

            self.label_status.configure(
                text="⏸ Aula pausada"
            )

            self.botao_pausar.configure(
                text="▶ Retomar"
            )

        else:
            self.recorder.retomar()

            self.aula_pausada = False

            self.label_status.configure(
                text="● Gravando"
            )

            self.botao_pausar.configure(
                text="⏸ Pausar"
            )

    # ========================================================
    # WORKER DE TRANSCRIÇÃO
    # ========================================================

    def _worker_transcricao(self):
        while (
            not self.encerrar_transcricao.is_set()
            or not self.recorder.fila_blocos.empty()
        ):
            try:
                (
                    audio,
                    inicio_bloco
                ) = self.recorder.fila_blocos.get(
                    timeout=0.5
                )

            except queue.Empty:
                continue

            try:
                texto, tempo = (
                    self.whisper_service.transcrever(
                        audio
                    )
                )

                if texto:
                    timestamp = (
                        formatar_timestamp(
                            inicio_bloco
                        )
                    )

                    self.storage.salvar_transcricao(
                        timestamp,
                        texto
                    )

                    self.fila_ui.put(
                        (
                            "transcricao",
                            (
                                timestamp,
                                texto
                            )
                        )
                    )

                self.fila_ui.put(
                    (
                        "tempo",
                        tempo
                    )
                )

            except Exception as erro:
                self.fila_ui.put(
                    (
                        "erro",
                        str(erro)
                    )
                )

            finally:
                self.recorder.fila_blocos.task_done()

    # ========================================================
    # FINALIZAR
    # ========================================================

    def finalizar_aula(self):
        if not self.aula_ativa:
            return

        self.label_status.configure(
            text="Finalizando..."
        )

        self.botao_pausar.configure(
            state="disabled"
        )

        self.botao_finalizar.configure(
            state="disabled"
        )

        # Não bloqueamos a thread do Tkinter.
        threading.Thread(
            target=self._finalizar_em_background,
            daemon=True
        ).start()

    def _finalizar_em_background(self):
        try:
            self.recorder.parar()

            self.encerrar_transcricao.set()

            if self.thread_transcricao:
                self.thread_transcricao.join()

            self.storage.fechar()

            arquivos = (
                self.storage.arquivo_transcricao,
                self.storage.arquivo_audio
            )

            self.fila_ui.put(
                (
                    "finalizado",
                    arquivos
                )
            )

        except Exception as erro:
            self.fila_ui.put(
                (
                    "erro",
                    f"Erro ao finalizar:\n{erro}"
                )
            )

    # ========================================================
    # FILA UI
    # ========================================================

    def _processar_fila_ui(self):
        try:
            while True:
                tipo, dados = (
                    self.fila_ui.get_nowait()
                )

                if tipo == "modelo_pronto":
                    self.label_status.configure(
                        text="Pronto para iniciar"
                    )

                    self.botao_iniciar.configure(
                        state="normal"
                    )

                elif tipo == "transcricao":
                    timestamp, texto = dados

                    self.texto_transcricao.configure(
                        state="normal"
                    )

                    self.texto_transcricao.insert(
                        tk.END,
                        f"[{timestamp}] {texto}\n\n"
                    )

                    self.texto_transcricao.see(
                        tk.END
                    )

                    self.texto_transcricao.configure(
                        state="disabled"
                    )

                elif tipo == "tempo":
                    # Podemos exibir isso futuramente
                    # em uma barra de status.
                    pass

                elif tipo == "finalizado":
                    arquivo_txt, arquivo_wav = dados

                    self.aula_ativa = False
                    self.aula_pausada = False

                    self.label_status.configure(
                        text="Aula finalizada"
                    )

                    self.botao_iniciar.configure(
                        state="normal"
                    )

                    self.botao_pausar.configure(
                        state="disabled",
                        text="⏸ Pausar"
                    )

                    self.botao_finalizar.configure(
                        state="disabled"
                    )

                    messagebox.showinfo(
                        "Aula finalizada",
                        (
                            "Arquivos salvos:\n\n"
                            f"Transcrição:\n{arquivo_txt}\n\n"
                            f"Áudio:\n{arquivo_wav}"
                        )
                    )

                elif tipo == "erro":
                    messagebox.showerror(
                        "Erro",
                        dados
                    )

        except queue.Empty:
            pass

        self.root.after(
            100,
            self._processar_fila_ui
        )

    # ========================================================
    # FECHAR JANELA
    # ========================================================

    def _ao_fechar_janela(self):
        if self.aula_ativa:
            resposta = messagebox.askyesno(
                "Encerrar",
                (
                    "Existe uma aula em andamento.\n"
                    "Deseja finalizar e salvar antes de sair?"
                )
            )

            if not resposta:
                return

            self.label_status.configure(
                text="Finalizando..."
            )

            threading.Thread(
                target=self._finalizar_e_fechar,
                daemon=True
            ).start()

        else:
            self.root.destroy()

    def _finalizar_e_fechar(self):
        try:
            self.recorder.parar()

            self.encerrar_transcricao.set()

            if self.thread_transcricao:
                self.thread_transcricao.join()

            self.storage.fechar()

        finally:
            self.root.after(
                0,
                self.root.destroy
            )