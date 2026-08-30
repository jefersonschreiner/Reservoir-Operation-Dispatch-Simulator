# Módulo de leitura e processamento das séries sintéticas
# Responsável por carregar os arquivos CSV no formato largo (500 séries)
# e extrair a matriz NumPy de vazões afluentes e os metadados temporais

import os
import pandas as pd
import numpy as np

class LeitorSeries:
    # Interpretador de aquivo CSV com séries sintéticas de vazão afluente

    def __init__(self, caminhoArquivo: str) -> None:
        # Inicializa o leito e valida a existência do arquivo informado
        if not os.path.exists(caminhoArquivo):
            raise FileNotFoundError(f"[ERRO LEITURA] Arquivo de séries não encontrado: '{caminhoArquivo}'")

        self.caminhoArquivo = caminhoArquivo
        self.anosSimulados = None
        self.diasAno = None
        self.matrizVazoes = None
        self.nomesSeries = None

    def carregar_dados(self) -> None:
        # Lê o arquivo e extrai os vetores e a matriz de vazões
        try:
            df = pd.read_csv(self.caminhoArquivo, sep=';', decimal=',')
        except Exception as e:
            raise RuntimeError(f"[ERRO LEITURA] Falha ao ler o arquivo CSV '{self.caminhoArquivo}': {e}")

        # Validação das colunas mínimas de controle temporal
        colunasControle = ["ano_simulado", "dia_ano"]
        for col in colunasControle:
            if col not in df.columns:
                raise ValueError(f"[ERRO LEITURA] Coluna obrigatória '{col}' ausente no arquivo '{self.caminhoArquivo}'")

        # Separação dos metadados temporais
        self.anosSimulados = df["ano_simulado"].to_numpy(dtype=int)
        self.diasAno = df["dia_ano"].to_numpy(dtype=int)

        # Extração das colunas de séries (todas exceto as de controle)
        dfSeries = df.drop(columns=colunasControle)
        self.nomesSeries = list(dfSeries.columns)
        
        # Conversão direta para matriz NumPy float64 (dias x num_series)
        self.matrizVazoes = dfSeries.to_numpy(dtype=float)

    def obter_matriz_vazoes(self) -> np.ndarray:
        # Retorna a matriz NumPy de vazões (dias x num_series)
        if self.matrizVazoes is None:
            raise RuntimeError("[ERRO LEITURA] Execute carregar_dados() antes de obter a matriz de vazões.")
        return self.matrizVazoes

    def obter_metadados_temporais(self) -> dict[str, np.ndarray]:
        # Retorna os vetores de anos e dias simulados
        if self.anosSimulados is None:
            raise RuntimeError("[ERRO LEITURA] Execute carregar_dados() antes de obter os metadados.")
        
        return {
            "anos": self.anosSimulados,
            "dias": self.diasAno
        }