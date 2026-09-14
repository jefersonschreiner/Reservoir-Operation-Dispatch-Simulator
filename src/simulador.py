# Módulo de simulação do balanço hídrico e geração de energia
# Roda a simulação diária vetorizada sobre a matriz de vazões afluentes

# 1. Aplica as regras de operação e hierarquia de segurança hídrca;
# 2. Atualiza o volume armazenado e calcula o vertimento;
# 3. Determinar a cota do reservatório e a geração de energia diária;

import os 
import numpy as np
import pandas as pd

try:
    from pcv import PCVSystem
except ImportError:
    from src.pcv import PCVSystem

#Constante de conversão hídrica
SEGUNDOS_NO_DIA = 86400
M3_PARA_HM3 = 1e-6

class HDSS:
    # Motor de simulação de operação hídrica e energética para a UHE Foz do Areia

    def __init__(self, configUsina: dict) -> None:
        # Inicializa o simulador com os parâmetros físicos e limites da usina

        self.config = configUsina
        self._validar_configuracao()

        # Extração de parâmetros hídricos e físicos
        self.volMinHm3 = float(configUsina["volume"]["vol_min_hm3"])
        self.volMaxHm3 = float(configUsina["volume"]["vol_max_hm3"])
        self.qEcoM3s = float(configUsina["vazoes"]["q_eco_m3s"])
        
        # Instanciação da curva PCV
        pcvParams = configUsina["pcv"]
        self.pcvSystem = PCVSystem([
            pcvParams["pcv0"], pcvParams["pcv1"],
            pcvParams["pcv2"], pcvParams["pcv3"], pcvParams["pcv4"]
        ])

        # Extração de parâmetros de produção de energia
        producaoParams = configUsina["producao"]
        self.prodEsp = float(producaoParams["prod_esp"])
        self.cotaJusanteM = float(producaoParams["cota_jusante_m"])
        self.valorPerdas = float(producaoParams["valor_perdas"])
        self.tipoPerdas = int(producaoParams["tipo_perdas"])
        self.tipoTurbina = str(producaoParams["tipo_turbina"])
        # Eficiência da turbina: 0.85 (Francis) / 0.90 (outros tipos)
        self.eficienciaTurbina = 0.85 if self.tipoTurbina == "Francis" else 0.90
        self.numTurbinasOperando = int(producaoParams.get("num_turbinas_operando", producaoParams.get("num_turbinas", 4)))
        self.engolimentoEfetivoM3s = float(producaoParams.get("engolimento_efetivo_m3s", 0.0))
        if self.engolimentoEfetivoM3s > 0:
            self.qTurbMaxM3s = self.numTurbinasOperando * self.engolimentoEfetivoM3s
        else:
            self.qTurbMaxM3s = float(configUsina["vazoes"]["q_turb_max_m3s"])
        # Atributos para armazenar os resultados das simulações (matrizes NumPy)
        self.matrizVolumes = None
        self.matrizVertimento = None
        self.matrizProducao = None
        self.matrizDeficit = None
        self.matrizCotas = None
        self.matrizQTurbinada = None
        self.matrizCotaFinal = None
        self.matrizVariacaoVolume = None
        self.matrizVariacaoCota = None

    def _validar_configuracao(self) -> None:
        # Verifica se as chaves obrigatórias do arquivo de configuração existem
        chavesObrigatorias = ["volume", "vazoes", "pcv", "producao"]
        for chave in chavesObrigatorias:
            if chave not in self.config:
                raise ValueError(f"[ERRO HDSS] Configuração incompleta. Chave ausente: '{chave}'")

    def executar_simulacao(self, matrizAfluencia: np.ndarray, volInicialHm3: float, metaProducaoMw) -> None:
        # Executa a simulação diária vetorizada para todas as séries simultaneamente
        # matrizAfluencia deve ter formato (dias, num_series)
        if not isinstance(matrizAfluencia, np.ndarray):
            raise TypeError("[ERRO HDSS] 'matrizAfluencia' deve ser um np.ndarray.")
        
        numDias, numSeries = matrizAfluencia.shape

        vetorMetaProducaoMw = np.asarray(metaProducaoMw, dtype=float)
        if vetorMetaProducaoMw.ndim == 0:
            vetorMetaProducaoMw = np.full(numDias, float(vetorMetaProducaoMw))
        elif vetorMetaProducaoMw.shape[0] != numDias:
            raise ValueError("[ERRO HDSS] Comprimento de 'metaProducaoMw' não corresponde ao número de dias.")

        # Alocação de memória para matrizes de saída
        self.matrizVolumes = np.zeros((numDias, numSeries))
        self.matrizVertimento = np.zeros((numDias, numSeries))
        self.matrizProducao = np.zeros((numDias, numSeries))
        self.matrizDeficit = np.zeros((numDias, numSeries))
        self.matrizCotas = np.zeros((numDias, numSeries))
        self.matrizQTurbinada = np.zeros((numDias, numSeries))
        self.matrizCotaFinal = np.zeros((numDias, numSeries))
        self.matrizVariacaoVolume = np.zeros((numDias, numSeries))
        self.matrizVariacaoCota = np.zeros((numDias, numSeries))

        # Perda de carga (m), fixa ou percentual da queda bruta do dia
        # (percentual calculado sobre cotaMontante - cotaJusanteM, já que não
        # existe mais uma "altura bruta" fixa de projeto na config)
        if self.tipoPerdas == 1:
            percentualPerdas = self.valorPerdas / 100.0
        else:
            perdasM = self.valorPerdas

        volAtual = np.full(numSeries, volInicialHm3)

        # Laço temporal (passo diário) — vetorizado no eixo das séries
        for t in range(numDias):
            qAfluente = matrizAfluencia[t, :]

            # 1. Correção da cota/altura no início do dia, a partir do volume
            # que sobrou do dia anterior
            cotaInicio = self.pcvSystem.calcular_cota(volAtual)
            quedaBrutaM = np.maximum(0.0, cotaInicio - self.cotaJusanteM)

            if self.tipoPerdas == 1:
                perdasM = quedaBrutaM * percentualPerdas

            quedaLiquidaM = np.maximum(0.0, quedaBrutaM - perdasM)

            # 2. Vazão necessária para bater a meta de produção, dada a queda
            # líquida corrigida do dia (inverso da equação de potência)
            denominador = self.prodEsp * quedaLiquidaM * self.eficienciaTurbina
            metaProducaoMwDia = vetorMetaProducaoMw[t]
            qNecessariaM3s = np.divide(
                metaProducaoMwDia, denominador,
                out=np.zeros_like(denominador),
                where=denominador > 1e-9
            )

            # 3. Limite físico: engolimento máximo das turbinas em operação
            qTurbinadaAlvo = np.minimum(qNecessariaM3s, self.qTurbMaxM3s)

            # 4. Limite pela água disponível no dia: afluência + volume
            # armazenado acima do mínimo operativo
            volAfluenteHm3 = qAfluente * SEGUNDOS_NO_DIA * M3_PARA_HM3
            qArmazenadoDisponivelM3s = np.maximum(0.0, volAtual - self.volMinHm3) / (SEGUNDOS_NO_DIA * M3_PARA_HM3)
            qDisponivelM3s = qAfluente + qArmazenadoDisponivelM3s

            qTurbinada = np.clip(qTurbinadaAlvo, 0.0, qDisponivelM3s)

            # 5. Defluência mínima necessária (vazão ecológica)
            qDefluente = np.maximum(qTurbinada, self.qEcoM3s)
            volDefluenteHm3 = qDefluente * SEGUNDOS_NO_DIA * M3_PARA_HM3

            # 6. Balanço hídrico do dia
            volPrevisto = volAtual + volAfluenteHm3 - volDefluenteHm3

            # 7. Vertimento: excedente acima do volume máximo é vertido
            vertimentoHm3 = np.maximum(0.0, volPrevisto - self.volMaxHm3)
            qVertidaM3s = vertimentoHm3 / (SEGUNDOS_NO_DIA * M3_PARA_HM3)
            volAposVertimento = np.minimum(volPrevisto, self.volMaxHm3)

            # 8. Déficit de segurança hídrica
            deficitHm3 = np.maximum(0.0, self.volMinHm3 - volAposVertimento)

            # Ajuste final de volume, respeitando o volume mínimo
            volFinal = np.maximum(volAposVertimento, self.volMinHm3)

            # 9. Cota final do dia (vira a cota de início do dia seguinte)
            cotaFinal = self.pcvSystem.calcular_cota(volFinal)

            # 10. Variação do reservatório no dia
            variacaoVolumeHm3 = volFinal - volAtual
            variacaoCotaM = cotaFinal - cotaInicio

            # 11. Geração de energia (MW) com a cota corrigida no início do
            # dia e a vazão efetivamente turbinada
            producaoMw = self.prodEsp * qTurbinada * quedaLiquidaM * self.eficienciaTurbina

            # Persistência do estado no dia t
            self.matrizVolumes[t, :] = volFinal
            self.matrizVertimento[t, :] = qVertidaM3s
            self.matrizDeficit[t, :] = deficitHm3
            self.matrizCotas[t, :] = cotaInicio
            self.matrizCotaFinal[t, :] = cotaFinal
            self.matrizVariacaoVolume[t, :] = variacaoVolumeHm3
            self.matrizVariacaoCota[t, :] = variacaoCotaM
            self.matrizQTurbinada[t, :] = qTurbinada
            self.matrizProducao[t, :] = producaoMw
            
            # Atualiza o volume para o próximo dia
            volAtual = volFinal

    def obter_resultados(self) -> dict[str, np.ndarray]:
        # Retorna as matrizes resultantes da simulação após validação
        if self.matrizVolumes is None:
            raise RuntimeError("[ERRO HDSS] Rode executar_simulacao() antes de obter os resultados.")
        
        return {
            "volumes": self.matrizVolumes,
            "vertimento": self.matrizVertimento,
            "producao": self.matrizProducao,
            "deficit": self.matrizDeficit,
            "cotas": self.matrizCotas,
            "q_turbinada": self.matrizQTurbinada,
            "cota_final": self.matrizCotaFinal,
            "variacao_volume": self.matrizVariacaoVolume,
            "variacao_cota": self.matrizVariacaoCota,
        }