# Módulo de cálculo do resumo executivo de métricas da simulação
# Consolida os resultados diários em indicadores sintéticos (1 linha por série):
# Produção média/mínima, contagem de vertimentos, déficits, cotas e operação limite.

import numpy as np
import pandas as pd


class ResumoMetricas:
    #Calculador de indicadores estatísticos para as séries simuladas

    def __init__(self, resultadosHDSS: dict[str, np.ndarray], anosSimulados: np.ndarray, configUsina: dict) -> None:
        self.resultados = resultadosHDSS
        self.anosSimulados = anosSimulados
        self.config = configUsina

    def calcular_resumo(self) -> pd.DataFrame:
        matrizProducao = self.resultados["producao"]       # MW
        matrizVertimento = self.resultados["vertimento"]   # m³/s
        matrizVolumes = self.resultados["volumes"]         # hm³
        matrizDeficit = self.resultados["deficit"]         # hm³
        matrizCotas = self.resultados["cotas"]             # m
        matrizQTurb = self.resultados["q_turbinada"]       # m³/s

        numDias, numSeries = matrizProducao.shape
        qTurbMax = float(self.config["vazoes"]["q_turb_max_m3s"])
        volMax = float(self.config["volume"]["vol_max_hm3"])
        volMin = float(self.config["volume"]["vol_min_hm3"])

        anosUnicos = np.unique(self.anosSimulados)
        numAnos = len(anosUnicos)

        # Reorganizar produção por ano: (anos, 365, series)
        prodPorAno = matrizProducao.reshape((numAnos, 365, numSeries))
        prodMediaAnualPorSerie = np.mean(prodPorAno, axis=(0, 1))               # MWmédio geral
        prodMediaAnualPorAno = np.mean(prodPorAno, axis=1)                      # (anos, series)
        prodMinimaAnualPorSerie = np.min(prodMediaAnualPorAno, axis=0)          # Menor média anual

        # Indicadores de vertimento
        segundosNoDia = 86400
        m3ParaHm3 = 1e-6
        vertimentoHm3Diario = matrizVertimento * segundosNoDia * m3ParaHm3
        diasVertimento = np.sum(matrizVertimento > 0.001, axis=0)
        volTotalVertidoHm3 = np.sum(vertimentoHm3Diario, axis=0)

        # Indicadores de déficit / violação de volume mínimo
        diasViolacaoVolMin = np.sum(matrizDeficit > 0.0001, axis=0)
        volTotalDeficitHm3 = np.sum(matrizDeficit, axis=0)

        # Indicadores de cota e EAR
        cotaMinima = np.min(matrizCotas, axis=0)
        cotaMedia = np.mean(matrizCotas, axis=0)
        
        # EAR (Energia Armazenada / Volume Útil %)
        volUtilMax = volMax - volMin
        earPercentualDiario = np.maximum(0.0, (matrizVolumes - volMin) / volUtilMax) * 100.0
        earMinimaPercentual = np.min(earPercentualDiario, axis=0)

        # Dias operando em capacidade máxima de turbinamento
        diasQTurbMax = np.sum(matrizQTurb >= (qTurbMax - 0.01), axis=0)

        # Montagem do DataFrame final (500 linhas)
        linhasResumo = []
        for i in range(numSeries):
            linhasResumo.append({
                "serie": f"serie_{i+1:04d}",
                "energia_media_mw": round(prodMediaAnualPorSerie[i], 4),
                "energia_minima_anual_mw": round(prodMinimaAnualPorSerie[i], 4),
                "dias_com_vertimento": int(diasVertimento[i]),
                "vol_total_vertido_hm3": round(volTotalVertidoHm3[i], 4),
                "dias_violacao_vol_min": int(diasViolacaoVolMin[i]),
                "vol_total_deficit_hm3": round(volTotalDeficitHm3[i], 4),
                "cota_minima_m": round(cotaMinima[i], 4),
                "cota_media_m": round(cotaMedia[i], 4),
                "ear_minima_pct": round(earMinimaPercentual[i], 4),
                "dias_teto_turbinamento": int(diasQTurbMax[i]),
            })

        return pd.DataFrame(linhasResumo)