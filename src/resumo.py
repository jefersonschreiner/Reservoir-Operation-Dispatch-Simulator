# Módulo de cálculo do resumo executivo de métricas da simulação
# Consolida os resultados diários em indicadores sintéticos (1 linha por série):
# Produção média/mínima, contagem de vertimentos, déficits, cotas e operação limite.

import numpy as np
import pandas as pd

class ResumoMetricas:
    #Calculador de indicadores estatísticos para as séries simuladas

    def __init__(self, resultadosHDSS, anosSimulados, configUsina, vetorMetaMw: np.ndarray | None = None) -> None:
        self.resultados = resultadosHDSS
        self.anosSimulados = anosSimulados
        self.config = configUsina
        self.vetorMetaMw = vetorMetaMw

    def calcular_resumo(self) -> pd.DataFrame:
        matrizProducao = self.resultados["producao"]       # MW
        matrizVertimento = self.resultados["vertimento"]   # m³/s
        matrizVolumes = self.resultados["volumes"]         # hm³
        matrizDeficit = self.resultados["deficit"]         # hm³
        matrizCotas = self.resultados["cotas"]             # m
        matrizQTurb = self.resultados["q_turbinada"]       # m³/s
        matrizVariacaoVolume = self.resultados.get("variacao_volume")  # hm³/dia
        matrizVariacaoCota = self.resultados.get("variacao_cota")      # m/dia

        numDias, numSeries = matrizProducao.shape
        producaoParams = self.config.get("producao", {})
        numTurbinasOperando = int(producaoParams.get("num_turbinas_operando", producaoParams.get("num_turbinas", 4)))
        engolimentoEfetivo = float(producaoParams.get("engolimento_efetivo_m3s", 0.0))
        qTurbMax = (numTurbinasOperando * engolimentoEfetivo) if engolimentoEfetivo > 0 else float(self.config["vazoes"]["q_turb_max_m3s"])
        volMax = float(self.config["volume"]["vol_max_hm3"])
        volMin = float(self.config["volume"]["vol_min_hm3"])
        if self.vetorMetaMw is not None:
            vetorMeta = np.asarray(self.vetorMetaMw, dtype=float)
            if vetorMeta.shape[0] != numDias:
                raise ValueError("[ERRO RESUMO] 'vetorMetaMw' não tem o mesmo número de dias da simulação.")
        else:
            metaGlobal = float(self.config.get("despacho", {}).get("meta_producao_mw", 0.0))
            vetorMeta = np.full(numDias, metaGlobal)
        metaMatriz = vetorMeta[:, np.newaxis]
        metaMediaMw = float(np.mean(vetorMeta))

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

        # Indicadores de aderência à meta de produção
        toleranciaMw = 0.5
        diasMetaAtingida = np.sum(matrizProducao >= (metaMatriz - toleranciaMw), axis=0)
        aderenciaMetaPct = (diasMetaAtingida / numDias) * 100.0
        deficitEnergiaDiario = np.maximum(0.0, metaMatriz - matrizProducao)
        deficitEnergiaMedioMw = np.mean(deficitEnergiaDiario, axis=0)

        # Indicadores de variação do reservatório
        if matrizVariacaoVolume is not None:
            variacaoVolumeMediaHm3 = np.mean(matrizVariacaoVolume, axis=0)
            maiorSubidaVolumeHm3 = np.max(matrizVariacaoVolume, axis=0)
            maiorQuedaVolumeHm3 = np.min(matrizVariacaoVolume, axis=0)
        if matrizVariacaoCota is not None:
            maiorSubidaCotaM = np.max(matrizVariacaoCota, axis=0)
            maiorQuedaCotaM = np.min(matrizVariacaoCota, axis=0)
        
        # Montagem do DataFrame final (500 linhas)
        linhasResumo = []
        for i in range(numSeries):
            linha = {
                "serie": f"serie_{i+1:04d}",
                "energia_media_mw": round(prodMediaAnualPorSerie[i], 4),
                "energia_minima_anual_mw": round(prodMinimaAnualPorSerie[i], 4),
                "meta_producao_media_mw": round(metaMediaMw, 4),
                "dias_meta_atingida": int(diasMetaAtingida[i]),
                "aderencia_meta_pct": round(aderenciaMetaPct[i], 4),
                "deficit_energia_medio_mw": round(deficitEnergiaMedioMw[i], 4),
                "dias_com_vertimento": int(diasVertimento[i]),
                "vol_total_vertido_hm3": round(volTotalVertidoHm3[i], 4),
                "dias_violacao_vol_min": int(diasViolacaoVolMin[i]),
                "vol_total_deficit_hm3": round(volTotalDeficitHm3[i], 4),
                "cota_minima_m": round(cotaMinima[i], 4),
                "cota_media_m": round(cotaMedia[i], 4),
                "ear_minima_pct": round(earMinimaPercentual[i], 4),
                "dias_teto_turbinamento": int(diasQTurbMax[i]),
            }
            if matrizVariacaoVolume is not None:
                linha["variacao_volume_media_hm3_dia"] = round(variacaoVolumeMediaHm3[i], 4)
                linha["maior_subida_volume_hm3"] = round(maiorSubidaVolumeHm3[i], 4)
                linha["maior_queda_volume_hm3"] = round(maiorQuedaVolumeHm3[i], 4)
            if matrizVariacaoCota is not None:
                linha["maior_subida_cota_m"] = round(maiorSubidaCotaM[i], 4)
                linha["maior_queda_cota_m"] = round(maiorQuedaCotaM[i], 4)
            linhasResumo.append(linha)

        return pd.DataFrame(linhasResumo)