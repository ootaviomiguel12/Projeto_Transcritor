def remover_repeticao(texto_anterior, texto_atual):
    """
    Remove palavras repetidas no começo do texto atual
    que já apareceram no final do texto anterior.

    Isso é necessário por causa do overlap dos blocos de áudio.
    """

    if not texto_anterior:
        return texto_atual

    palavras_anterior = texto_anterior.split()
    palavras_atual = texto_atual.split()

    max_overlap = min(
        len(palavras_anterior),
        len(palavras_atual),
        15
    )

    for tamanho in range(max_overlap, 0, -1):

        final_anterior = palavras_anterior[-tamanho:]
        inicio_atual = palavras_atual[:tamanho]

        final_normalizado = [
            palavra.lower().strip(".,!?;:")
            for palavra in final_anterior
        ]

        inicio_normalizado = [
            palavra.lower().strip(".,!?;:")
            for palavra in inicio_atual
        ]

        if final_normalizado == inicio_normalizado:

            return " ".join(
                palavras_atual[tamanho:]
            )

    return texto_atual