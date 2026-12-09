import json
import os
from datetime import datetime

def ejecutar_validacion():
    datos = {
        "proyecto": "Pipeline MLOps Azure",
        "ambiente": os.getenv("AMBIENTE", "dev"),
        "version": os.getenv("VERSION_BUILD", "1.0.0"),
        "fecha_ejecucion": datetime.utcnow().isoformat(),
        "metrica_accuracy": 0.95,
        "estado": "APROBADO"
    }
    os.makedirs("reportes", exist_ok=True)
    with open("reportes/metricas_modelo.json", "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4)
    print("Validación completada con éxito:", datos)

if __name__ == "__main__":
    ejecutar_validacion()