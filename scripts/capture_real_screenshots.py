import os
import time
import json
import base64
import subprocess
import requests
import websocket

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DATA_DIR = r"C:\Users\isaix\AppData\Local\Temp\chrome_cdp_session"
OUT_DIR = r"C:\Users\isaix\Downloads\proyecto\proyecto_agronomia_e9\docs\evidencias"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. Iniciar Chrome con depuración remota
cmd = [
    CHROME_PATH,
    "--headless=new",
    "--remote-debugging-port=9222",
    f"--user-data-dir={DATA_DIR}",
    "--window-size=412,892",
    "--disable-gpu",
    "http://127.0.0.1:8088/"
]

print("[*] Iniciando Chrome Headless con CDP en puerto 9222...")
proc = subprocess.Popen(cmd)
time.sleep(3)

try:
    # 2. Esperar a que Chrome abra el puerto CDP
    tabs = []
    for attempt in range(12):
        try:
            res = requests.get("http://127.0.0.1:9222/json", timeout=2)
            tabs = res.json()
            if tabs:
                break
        except Exception as err:
            time.sleep(1)
            
    print("[*] Pestañas detectadas:", len(tabs))
    ws_url = tabs[0]["webSocketDebuggerUrl"]
    print("[*] Conectando a:", ws_url)
    
    ws = websocket.create_connection(ws_url)
    msg_id = 0
    
    def send_cmd(method, params=None):
        global msg_id
        msg_id += 1
        payload = {"id": msg_id, "method": method, "params": params or {}}
        ws.send(json.dumps(payload))
        while True:
            resp = json.loads(ws.recv())
            if resp.get("id") == msg_id:
                return resp.get("result", {})
                
    def click_at(x, y):
        print(f"[*] Clic en ({x}, {y})")
        send_cmd("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
        time.sleep(0.1)
        send_cmd("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left"})

    def save_screen(filename):
        res = send_cmd("Page.captureScreenshot", {"format": "png"})
        b64 = res.get("data")
        if b64:
            fpath = os.path.join(OUT_DIR, filename)
            with open(fpath, "wb") as f:
                f.write(base64.b64decode(b64))
            print(f"[OK] Guardado: {filename} ({len(b64)} bytes)")
            return True
        return False

    # Esperar carga inicial de Flutter Web (3 segundos)
    time.sleep(3)
    save_screen("real_01_login.png")

    # Hacer clic en botón Docente o Admin (en x=206, y=695 aprox, o botón Ingresar)
    # En pantalla de 412x892:
    # El botón Docente está en el tercio medio horizontal (~206) y alrededor de y=670-710
    # O el botón Admin en x=330, y=690
    click_at(206, 690) # Clic en Docente
    time.sleep(2.5)
    save_screen("real_02_dashboard.png")

    # En el BottomNavigationBar (y=860 aprox):
    # Tab 0 (Mando): x=41
    # Tab 1 (Cámaras): x=123
    # Tab 2 (Insumos): x=206
    # Tab 3 (Alertas): x=288
    # Tab 4 (Credencial): x=370

    # 1. Pestaña Cámaras
    click_at(123, 860)
    time.sleep(2)
    save_screen("real_03_camaras.png")

    # 2. Pestaña Insumos
    click_at(206, 860)
    time.sleep(2)
    save_screen("real_04_insumos.png")

    # 3. Pestaña Alertas
    click_at(288, 860)
    time.sleep(2)
    save_screen("real_05_alertas.png")

    # 4. Pestaña Credencial
    click_at(370, 860)
    time.sleep(2)
    save_screen("real_06_credencial.png")

    # 5. Volver a Insumos y abrir Trazabilidad (pestana superior ISO en x=300, y=90)
    click_at(206, 860)
    time.sleep(1)
    click_at(300, 95) # Tab Trazabilidad ISO
    time.sleep(1.5)
    save_screen("real_07_trazabilidad.png")

    ws.close()
    print("[*] Proceso completado con éxito.")

except Exception as e:
    print("[!] Error en captura:", e)
finally:
    proc.terminate()
