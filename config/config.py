# CONFIGURAÇÃO - UHE Foz do Areia

CONFIG_USINA = {

    "usina": {
        "cod_usina": 0,
        "nome": "Foz do Areia",
    },

    # Curva Cota x Volume (PCV)
    # cota = pcv0 + pcv1*V + pcv2*V^2 + pcv3*V^3 + pcv4*V^4
    "pcv": {
        "pcv0": 650.87598,
        "pcv1": 0.034986801,
        "pcv2": -6.50018e-06,
        "pcv3": 7.7779688e-10,
        "pcv4": -3.9528598e-14,
    },

    # Limites do reservatório (hm3)
    "volume": {
        "vol_min_hm3": 1974.40,     # Volume mínimo operativo
        "vol_max_hm3": 5778.15,     # Volume máximo operativo
        "volume_inicial_hm3": 5778.15, # parâmetro de simulação (definido por rodada)
    },

    # Limites de vazão (m3/s)
    "vazoes": {
        "q_turb_min_m3s": 0.0,       # Vazão turbinada mínima
        "q_turb_max_m3s": 1116.0,    # 3 turbinas x 372 m3/s de engolimento efetivo
        "q_defl_min_m3s": 77.90,     # Defluência mínima
        "q_eco_m3s": 77.90,          # Vazão ecológica = defluência mínima
    },

    # Parâmetros de produção de energia
    "producao": {
        "prod_esp": 0.009025,        # Prod.Esp.(MW/m3/s/m)
        "cota_jusante_m": 602.00,    # Cota média do canal de fuga (fixa)
        "valor_perdas": 1.77,        # Perda de carga hidráulica (m)
        "tipo_perdas": 2,            # 1 = percentual (%) | 2 = fixa em metros (m)
        "num_turbinas_operando": 3,  # Número de turbinas operando (informativo)    
        "num_turbinas": 4,           # Número de turbinas (informativo / conferência)
        "engolimento_efetivo_m3s": 372.0, # Engolimento efetivo por turbina (informativo)
        "altura_efetiva_m": 135.0,   # Altura efetiva de projeto (informativo / conferência)
        "tipo_turbina": "Francis",   # define eficiência: 0.85 (Francis) / 0.90 (outros)
    },

    "despacho": {
        "modo_meta": "mensal", # global ou mensal 
        "meta_producao_mw": 716,  # Meta diária de geração (MW) - Global
        "meta_producao_mensal_mw": {
            1: 690, # Janeiro
            2: 586, # Fevereiro
            3: 438, # Março
            4: 337, # Abril
            5: 405, # Maio
            6: 569, # Junho
            7: 702, # Julho
            8: 659, # Agosto
            9: 646, # Setembro
            10: 735, # Outubro
            11: 737, # Novembro
            12: 761, # Dezembro
        }
    },
}