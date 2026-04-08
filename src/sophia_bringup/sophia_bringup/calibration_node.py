import uvicorn

from .calibrator.web import app


def main():
    print("[INFO] Iniciando servidor de calibracion en http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")

if __name__ == "__main__":
    main()