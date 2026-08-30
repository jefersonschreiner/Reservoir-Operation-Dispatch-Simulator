# Módulo de utilidades e rotinas auxiliares do projeto HDSS

import os
import pandas as pd

def garantir_diretorio(caminhoDiretorio: str) -> None:
    # Cria os diretórios necessários no disco caso não existam
    if not os.path.exists(caminhoDiretorio):
        os.makedirs(caminhoDiretorio, exist_ok=True)

def salvar_dataframe_csv_ptbr(df: pd.DataFrame, caminhoSaida: str) -> None:
    # Salva um DataFrame em formato CSV adaptado para o padrão brasileiro (sep=';', decimal=',')
    try:
        df.to_csv(caminhoSaida, index=False, sep=';', decimal=',')
    except Exception as e:
        raise RuntimeError(f"[ERRO UTILIDADES] Falha ao exportar CSV '{caminhoSaida}': {e}")