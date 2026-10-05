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

def carregar_meta_diaria_csv(caminhoCsv: str, diasAno: np.ndarray, anosSimulados: np.ndarray | None = None) -> np.ndarray:
    # Lê o CSV de metas e devolve 1 meta (MW) para cada linha da série temporal
    if not os.path.exists(caminhoCsv):
        raise FileNotFoundError(f"[ERRO CONFIG] Arquivo de meta diária não encontrado: '{caminhoCsv}'")

    dfMeta = pd.read_csv(caminhoCsv, sep=';', decimal=',')

    for col in ("dia_ano", "meta_mw"):
        if col not in dfMeta.columns:
            raise ValueError(f"[ERRO CONFIG] Coluna obrigatória '{col}' ausente em '{caminhoCsv}'")

    usaAno = "ano_simulado" in dfMeta.columns
    chaves = ["ano_simulado", "dia_ano"] if usaAno else ["dia_ano"]

    if usaAno and anosSimulados is None:
        raise ValueError("[ERRO CONFIG] CSV tem 'ano_simulado', mas os anos da série não foram informados.")
    if dfMeta[chaves + ["meta_mw"]].isna().any().any():
        raise ValueError(f"[ERRO CONFIG] '{caminhoCsv}' contém células vazias/não numéricas.")
    if dfMeta.duplicated(subset=chaves).any():
        raise ValueError(f"[ERRO CONFIG] '{caminhoCsv}' contém chaves {chaves} duplicadas.")
    if (dfMeta["meta_mw"] < 0).any():
        raise ValueError(f"[ERRO CONFIG] '{caminhoCsv}' contém meta_mw negativa.")

    # Chave de cada linha da série; o merge 'left' preserva a ordem original
    dfChaves = pd.DataFrame({"dia_ano": np.asarray(diasAno, dtype=int)})
    if usaAno:
        dfChaves["ano_simulado"] = np.asarray(anosSimulados, dtype=int)

    dfJunto = dfChaves.merge(dfMeta[chaves + ["meta_mw"]], on=chaves, how="left")

    if dfJunto["meta_mw"].isna().any():
        faltando = dfJunto.loc[dfJunto["meta_mw"].isna(), chaves].drop_duplicates()
        raise ValueError(f"[ERRO CONFIG] Meta diária ausente para {len(faltando)} chave(s). "
                         f"Exemplos: {faltando.head(5).to_dict('records')}")

    return dfJunto["meta_mw"].to_numpy(dtype=float)

def construir_vetor_meta_producao_mw(diasAno: np.ndarray, despachoConfig: dict,
                                     anosSimulados: np.ndarray | None = None,
                                     pastaRaiz: str | None = None) -> np.ndarray:

    diasAno = np.asarray(diasAno)
    modoMeta = str(despachoConfig.get("modo_meta", "global")).lower()

    if modoMeta == "diaria":                                   # <-- novo
        arquivoMeta = despachoConfig.get("arquivo_meta_diaria")
        if not arquivoMeta:
            raise ValueError("[ERRO CONFIG] modo_meta='diaria', mas 'arquivo_meta_diaria' não foi definido.")
        if not os.path.isabs(arquivoMeta) and pastaRaiz:
            arquivoMeta = os.path.join(pastaRaiz, arquivoMeta)
        return carregar_meta_diaria_csv(arquivoMeta, diasAno, anosSimulados)
    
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
        if modoMeta != "global": 
            raise ValueError(f"[ERRO CONFIG] modo_meta inválido: '{modoMeta}'. Use 'global', 'mensal' ou 'diaria'.")
        metaGlobal = float(despachoConfig.get("meta_producao_mw", 0.0))
        return np.full(diasAno.shape[0], metaGlobal)
    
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

def calcular_coeficiente_transferencia(cfg: dict) -> float:
    # Calcula o coeficiente de transferência (m3/s/km2) a partir da área de drenagem
    aUsina = cfg.get("area_usina_km2")
    aEstacao = cfg.get("area_estacao_km2")

    if aUsina is None or aEstacao is None:
        raise ValueError("[ERRO CONFIG] 'area_usina_km2' e 'area_estacao_km2' devem ser definidos em 'transferencia'.")

    if aEstacao <= 0:
        raise ValueError("[ERRO CONFIG] 'area_estacao_km2' deve ser maior que zero.")

    k = float(aUsina) / float(aEstacao)

    return k