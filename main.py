# Script principal de execução do pipeline HDSS
# Orquestra: Leitura de dados -> Motor HDSS -> Exportação dos 3 CSVs de operação bruta

import os
import sys
import glob
import time
import traceback
import multiprocessing
import pandas as pd

# main.py está na raiz do projeto, então a raiz é a própria pasta deste arquivo
PASTA_RAIZ = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.path.join(PASTA_RAIZ, "dados")
sys.path.append(os.path.join(PASTA_RAIZ, "config"))
sys.path.append(os.path.join(PASTA_RAIZ, "src"))

from config import CONFIG_USINA
from interpretador import LeitorSeries
from simulador import HDSS
from resumo import ResumoMetricas 
from utilidades import (garantir_diretorio, salvar_dataframe_csv_ptbr, 
                        construir_vetor_meta_producao_mw, calcular_coeficiente_transferencia)

def rodar_pipeline(caminhoCsvEntrada: str) -> None:
    # Determinar nome da simulação e metodologia (MFB, MOF ou MJD)
    nomeArquivo = os.path.basename(caminhoCsvEntrada)
    nomeBase = os.path.splitext(nomeArquivo)[0]  # ex: MJD_1931-1969
    
    metodologia = nomeBase.split('_')[0]         # MFB, MOF ou MJD
    
    pastaResultado = os.path.join(PASTA_RAIZ, "resultados", metodologia, nomeBase)
    garantir_diretorio(pastaResultado)

    print(f"--> Iniciando simulação para: {nomeBase}")
    timeInicio = time.time()

    # 1. Leitura do arquivo de entrada
    leitor = LeitorSeries(caminhoCsvEntrada)
    leitor.carregar_dados()
    matrizVazoes = leitor.obter_matriz_vazoes()

    # Transferência estação -> usina (razão de áreas de drenagem)
    coefTransf = calcular_coeficiente_transferencia(CONFIG_USINA["transferencia"])
    matrizVazoes = matrizVazoes * coefTransf

    metadados = leitor.obter_metadados_temporais()
    nomesSeries = leitor.nomesSeries

    # 2. Execução do Motor HDSS
    hdss = HDSS(CONFIG_USINA)
    volInicial = float(CONFIG_USINA["volume"]["volume_inicial_hm3"])
    vetorMetaProducaoMW = construir_vetor_meta_producao_mw(
                metadados["dias"], CONFIG_USINA["despacho"],
                anosSimulados=metadados["anos"], pastaRaiz=PASTA_RAIZ)
    hdss.executar_simulacao(matrizVazoes, volInicial, vetorMetaProducaoMW)
    resultados = hdss.obter_resultados()

    # 2.1 Resumo de métricas, comparando sempre com a meta do dia   <-- novo
    dfResumo = ResumoMetricas(
        resultados, metadados["anos"], CONFIG_USINA,
        vetorMetaMw=vetorMetaProducaoMW).calcular_resumo()

    # 3. Formatação das 3 matrizes de séries diárias
    colunasControle = {
        "ano_simulado": metadados["anos"],
        "dia_ano": metadados["dias"]
    }

    dfProducao = pd.concat(
    [pd.DataFrame(colunasControle), pd.DataFrame(resultados["producao"], columns=nomesSeries)],
    axis=1)

    dfVertimento = pd.concat(
    [pd.DataFrame(colunasControle), pd.DataFrame(resultados["vertimento"], columns=nomesSeries)],
    axis=1)

    dfVolumes = pd.concat(
    [pd.DataFrame(colunasControle), pd.DataFrame(resultados["volumes"], columns=nomesSeries)],
    axis=1)

    # 4. Exportação dos 3 arquivos CSV de operação bruta
    salvar_dataframe_csv_ptbr(dfProducao, os.path.join(pastaResultado, f"{nomeBase}_producao.csv"))
    salvar_dataframe_csv_ptbr(dfVertimento, os.path.join(pastaResultado, f"{nomeBase}_vertimento.csv"))
    salvar_dataframe_csv_ptbr(dfVolumes, os.path.join(pastaResultado, f"{nomeBase}_volumes.csv"))
    salvar_dataframe_csv_ptbr(dfResumo, os.path.join(pastaResultado, f"{nomeBase}_resumo.csv"))

    tempoDecorrido = time.time() - timeInicio
    print(f"    Simulação concluída com sucesso! Resultados salvos em: {pastaResultado}")
    print(f"    Tempo decorrido: {tempoDecorrido:.2f} segundos")

def _worker_rodar_pipeline(caminhoCsvEntrada: str) -> tuple[str, bool, str]:
    nomeArquivo = os.path.basename(caminhoCsvEntrada)
    try:
        rodar_pipeline(caminhoCsvEntrada)
        return (nomeArquivo, True, "")  
    except Exception as e:
        return (nomeArquivo, False, str(e))

def encontrar_bancos(pastaDados: str) -> list[str]:
    # Busca recursiva por todos os .csv dentro da pasta de dados
    padraoBusca = os.path.join(pastaDados, "**", "*.csv")
    return sorted(glob.glob(padraoBusca, recursive=True))

def rodar_lote(pastaDados: str, numProcessos: int = 4) -> None:
    # Roda o pipeline para todos os bancos encontrados em pastaDados,
    # distribuindo entre numProcessos processos em paralelo.
    arquivos = encontrar_bancos(pastaDados)

    if not arquivos:
        print(f"[AVISO] Nenhum arquivo .csv encontrado em: {pastaDados}")
        return

    print(f"Encontrados {len(arquivos)} banco(s) em '{pastaDados}'.")
    print(f"Rodando com {numProcessos} processo(s) em paralelo.\n")

    tempoInicioLote = time.time()

    with multiprocessing.Pool(processes=numProcessos) as pool:
        resultados = pool.map(_worker_rodar_pipeline, arquivos)

    sucesso = [nome for nome, ok, _ in resultados if ok]
    falha = [(nome, msg) for nome, ok, msg in resultados if not ok]

    tempoTotalLote = time.time() - tempoInicioLote

    print("=" * 60)
    print(f"Concluído: {len(sucesso)} sucesso(s), {len(falha)} falha(s) de {len(arquivos)} banco(s).")
    print(f"Tempo total do lote: {tempoTotalLote:.2f} segundos ({tempoTotalLote/60:.2f} min)")
    if falha:
        print("\nBancos com falha:")
        for nome, erro in falha:
            print(f"  - {nome}: {erro}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Caminho de um único arquivo informado na linha de comando
        rodar_pipeline(sys.argv[1])
    else:
        # Nenhum argumento: varre e roda todos os bancos em dados/
        rodar_lote(PASTA_DADOS)