"""Robo do Estado do Mar - app Pesca Aqui.
Baixa a previsao de ondas do Copernicus Marine e gera tabelas leves por regiao.
Generated using E.U. Copernicus Marine Service Information.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import copernicusmarine
from scipy.ndimage import binary_dilation

DATASET = "cmems_mod_glo_wav_anfc_0.083deg_PT3H-i"
VARIAVEL = "VHM0"      # altura significativa das ondas (m)
HORAS_FRENTE = 48      # previsao das proximas 48 horas
AGRUPAR = 3            # junta 3x3 quadrados: 0,25 grau (~27 km)
FAIXA_COSTA = 2        # guarda so os quadrados de mar perto da costa
SAIDA = "publicar"
CREDITO = "Generated using E.U. Copernicus Marine Service Information"

REGIOES = {
    "america_sul": {"nome": "America do Sul", "lat": [-60, 15], "lon": [-95, -25]},
    "america_norte": {"nome": "America do Norte e Caribe", "lat": [5, 62], "lon": [-170, -50]},
    "europa": {"nome": "Europa e Mediterraneo", "lat": [27, 72], "lon": [-32, 45]},
}


def processar(chave, reg, inicio, fim):
    print(f"Regiao {chave}...", flush=True)
    ds = copernicusmarine.open_dataset(
        dataset_id=DATASET,
        variables=[VARIAVEL],
        minimum_latitude=reg["lat"][0],
        maximum_latitude=reg["lat"][1],
        minimum_longitude=reg["lon"][0],
        maximum_longitude=reg["lon"][1],
        start_datetime=inicio.strftime("%Y-%m-%dT%H:%M:%S"),
        end_datetime=fim.strftime("%Y-%m-%dT%H:%M:%S"),
    )
    da = ds[VARIAVEL].load()
    da = da.coarsen(latitude=AGRUPAR, longitude=AGRUPAR, boundary="trim").mean(skipna=True)

    valores = da.values  # tempo x latitude x longitude
    lats = da["latitude"].values
    lons = da["longitude"].values
    horas = [str(np.datetime_as_string(t, unit="m")) + "Z" for t in da["time"].values]

    mar = np.isfinite(valores).any(axis=0)
    costa = mar & binary_dilation(~mar, iterations=FAIXA_COSTA)

    pontos = []
    for i, j in np.argwhere(costa):
        serie = [None if not np.isfinite(v) else int(round(float(v) * 10)) for v in valores[:, i, j]]
        pontos.append([round(float(lats[i]), 3), round(float(lons[j]), 3), serie])

    dados = {
        "fonte": CREDITO,
        "regiao": chave,
        "atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "unidade": "decimetros (altura significativa das ondas)",
        "horas": horas,
        "pontos": pontos,
    }
    caminho = os.path.join(SAIDA, f"{chave}.json")
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  {len(pontos)} pontos, {os.path.getsize(caminho) // 1024} KB", flush=True)


def main():
    os.makedirs(SAIDA, exist_ok=True)
    agora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    fim = agora + timedelta(hours=HORAS_FRENTE)

    for chave, reg in REGIOES.items():
        try:
            processar(chave, reg, agora, fim)
        except Exception as erro:
            # Se uma regiao falhar, nada e publicado e os dados antigos continuam no ar.
            print(f"ERRO na regiao {chave}: {erro}", flush=True)
            sys.exit(1)

    indice = {
        "fonte": CREDITO,
        "atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "regioes": [
            {"id": k, "nome": r["nome"], "lat": r["lat"], "lon": r["lon"], "arquivo": f"{k}.json"}
            for k, r in REGIOES.items()
        ],
    }
    with open(os.path.join(SAIDA, "regioes.json"), "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, separators=(",", ":"))

    with open(os.path.join(SAIDA, "_headers"), "w", encoding="utf-8") as f:
        f.write("/*\n  Cache-Control: public, max-age=1800\n")

    with open(os.path.join(SAIDA, "index.html"), "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset='utf-8'><title>Pesca Aqui - Estado do Mar</title>"
                f"<p>Dados do app Pesca Aqui. {CREDITO}.</p>")
    print("Pronto.", flush=True)


if __name__ == "__main__":
    main()
