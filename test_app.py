import os
import json
from app import ejecutar_validacion

def test_metricas_superan_umbral():
    ejecutar_validacion()
    assert os.path.exists("reportes/metricas_modelo.json")
    with open("reportes/metricas_modelo.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["metrica_accuracy"] >= 0.85
    print("Prueba unitaria SUPERADA.")

if __name__ == "__main__":
    test_metricas_superan_umbral()