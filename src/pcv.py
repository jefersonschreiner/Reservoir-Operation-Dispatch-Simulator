# Módulo de cálculo da Curva Cota x Volume (PCV) para reservatórios
# Fornece conversões entre volume armazenado (hm³) e cota do reservatório (m)

import numpy as np

class PCVSystem:
    # Sistema de cálculo da Polinomial Cota-Volume (PCV)

    def __init__(self, coeficientes: list[float] | np.ndarray) -> None:
        # Inicializa o polinômio cota-volume com os coeficientes [pcv0, pcv1, pcv2, pcv3, pcv4]
        if len(coeficientes) != 5:
            raise ValueError("[ERRO PCV] O vetor de coeficientes do PCV deve conter exatamente 5 elementos (pcv0 a pcv4).")
        
        self.coeficientes = np.array(coeficientes, dtype=float)

    def calcular_cota(self, volumeHm3: float | np.ndarray) -> float | np.ndarray:
        # Calcula a cota do reservatório (m) a partir do volume (hm³) usando o polinômio:
        # cota = pcv0 + pcv1*V + pcv2*V^2 + pcv3*V^3 + pcv4*V^4
        cota = (
            self.coeficientes[0] +
            self.coeficientes[1] * volumeHm3 +
            self.coeficientes[2] * (volumeHm3 ** 2) +
            self.coeficientes[3] * (volumeHm3 ** 3) +
            self.coeficientes[4] * (volumeHm3 ** 4)
        )
        return cota