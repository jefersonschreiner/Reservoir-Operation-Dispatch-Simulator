# Módulo de utilidades e rotinas auxiliares do projeto HDSS
import os
import numpy as np
import pandas as pd

_DIAS_POR_MES_ANO_PADRAO = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

def mes_do_dia_ano(diaAno: np.ndarray) -> np.ndarray:
    # Converte o dia do ano (1 a 365) no mês correspondente (1 a 12)
    diaAno = np.asarray(diaAno)
    cumulativoDias = np.cumsum(_DIAS_POR_MES_ANO_PADRAO)
    return np.searchsorted(cumulativoDias, diaAno - 1, side="right") + 1

def construir_vetor_meta_producao_mw(diasAno: np.ndarray, despachoConfig: dict) -> np.ndarray:
    # Monta o vetor diário de meta de produção (MW), com 1 valor por linha
    # da série temporal (mesmo comprimento de 'diasAno').
    #
    # modo_meta = "global": repete o mesmo valor (meta_producao_mw) em todos
    #             os dias -> útil para testar rapidamente outros patamares únicos.
    # modo_meta = "mensal": usa a meta do mês correspondente a cada dia
    #             (meta_producao_mensal_mw), permitindo sazonalidade na demanda.
    diasAno = np.asarray(diasAno)
    modoMeta = str(despachoConfig.get("modo_meta", "global")).lower()

    if modoMeta == "mensal":
        metaMensal = despachoConfig.get("meta_producao_mensal_mw")
        if metaMensal is None:
            raise ValueError("[ERRO CONFIG] modo_meta='mensal', mas 'meta_producao_mensal_mw' não foi definido.")

        if isinstance(metaMensal, dict):
            mesesFaltando = [m for m in range(1, 13) if m not in metaMensal]
            if mesesFaltando:
                raise ValueError(f"[ERRO CONFIG] 'meta_producao_mensal_mw' sem valor para o(s) mês(es): {mesesFaltando}")
            valoresPorMes = np.array([float(metaMensal[m]) for m in range(1, 13)])
        else:
            valoresPorMes = np.array([float(v) for v in metaMensal])
            if valoresPorMes.size != 12:
                raise ValueError("[ERRO CONFIG] 'meta_producao_mensal_mw' deve conter exatamente 12 valores (um por mês).")

        mesesArray = mes_do_dia_ano(diasAno)
        return valoresPorMes[mesesArray - 1]

    # modo_meta == "global" (padrão)
    metaGlobal = float(despachoConfig.get("meta_producao_mw", 0.0))
    return np.full(diasAno.shape[0], metaGlobal)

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