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
        self.qTurbMaxM3s = float(configUsina["vazoes"]["q_turb_max_m3s"])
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

        # Atributos para armazenar os resultados das simulações (matrizes NumPy)
        self.matrizVolumes = None
        self.matrizVertimento = None
        self.matrizProducao = None
        self.matrizDeficit = None
        self.matrizCotas = None
        self.matrizQTurbinada = None

    def _validar_configuracao(self) -> None:
        # Verifica se as chaves obrigatórias do arquivo de configuração existem
        chavesObrigatorias = ["volume", "vazoes", "pcv", "producao"]
        for chave in chavesObrigatorias:
            if chave not in self.config:
                raise ValueError(f"[ERRO HDSS] Configuração incompleta. Chave ausente: '{chave}'")

    def executar_simulacao(self, matrizAfluencia: np.ndarray, volInicialHm3: float) -> None:
        # Executa a simulação diária vetorizada para todas as séries simultaneamente
        # matrizAfluencia deve ter formato (dias, num_series)
        if not isinstance(matrizAfluencia, np.ndarray):
            raise TypeError("[ERRO HDSS] 'matrizAfluencia' deve ser um np.ndarray.")
        
        numDias, numSeries = matrizAfluencia.shape

        # Alocação de memória para matrizes de saída
        self.matrizVolumes = np.zeros((numDias, numSeries))
        self.matrizVertimento = np.zeros((numDias, numSeries))
        self.matrizProducao = np.zeros((numDias, numSeries))
        self.matrizDeficit = np.zeros((numDias, numSeries))
        self.matrizCotas = np.zeros((numDias, numSeries))
        self.matrizQTurbinada = np.zeros((numDias, numSeries))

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
            
            # 1. Determinação preliminar do turbinamento alvo
            qTurbinada = np.minimum(qAfluente, self.qTurbMaxM3s)
            
            # 2. Defluência mínima necessária (vazão ecológica)
            qDefluente = np.maximum(qTurbinada, self.qEcoM3s)
            
            # Conversão de vazões (m³/s) para volume diário em hm³
            volAfluenteHm3 = qAfluente * SEGUNDOS_NO_DIA * M3_PARA_HM3
            volDefluenteHm3 = qDefluente * SEGUNDOS_NO_DIA * M3_PARA_HM3
            
            # Balanço hídrico do dia
            volPrevisto = volAtual + volAfluenteHm3 - volDefluenteHm3
            
            # 3. Aplicação da hierarquia de segurança
            # Excesso acima do volume máximo gera vertimento
            vertimentoHm3 = np.maximum(0.0, volPrevisto - self.volMaxHm3)
            qVertidaM3s = vertimentoHm3 / (SEGUNDOS_NO_DIA * M3_PARA_HM3)
            volAposVertimento = np.minimum(volPrevisto, self.volMaxHm3)

            # Déficit: água "criada" para manter a defluência mínima quando o
            # volume previsto cai abaixo do volume mínimo operativo
            deficitHm3 = np.maximum(0.0, self.volMinHm3 - volAposVertimento)

            # Ajuste final de volume, respeitando o volume mínimo
            volFinal = np.maximum(volAposVertimento, self.volMinHm3)

            # 4. Cota do reservatório a partir do volume final do dia
            cotaMontante = self.pcvSystem.calcular_cota(volFinal)

            # 4b. Queda bruta = cota de montante (variável, função do volume) -
            # cota de jusante (fixa, canal de fuga)
            quedaBrutaM = np.maximum(0.0, cotaMontante - self.cotaJusanteM)

            # Perda de carga: percentual sobre a queda bruta do dia, ou fixa em metros
            if self.tipoPerdas == 1:
                perdasM = quedaBrutaM * percentualPerdas

            # 5. Geração de energia (MW) = prod_esp * Q_turbinada * queda líquida
            # queda líquida = cota montante - cota jusante - perdas
            quedaLiquidaM = np.maximum(0.0, quedaBrutaM - perdasM)
            producaoMw = self.prodEsp * qTurbinada * quedaLiquidaM * self.eficienciaTurbina

            # Persistência do estado no dia t
            self.matrizVolumes[t, :] = volFinal
            self.matrizVertimento[t, :] = qVertidaM3s
            self.matrizDeficit[t, :] = deficitHm3
            self.matrizCotas[t, :] = cotaMontante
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
            "q_turbinada": self.matrizQTurbinada
        }