#!/usr/bin/env python
import asyncio
import websockets
import json
import uuid
import time

# Identificador único para esta máquina local - ANOTA ESTE ID
LOCAL_MACHINE_ID = str(uuid.uuid4())[:8]
SERVER_URL = "ws://137.184.41.209:8765"

async def listen_for_messages():
    async with websockets.connect(SERVER_URL) as websocket:
        # Registrarse como máquina local
        await websocket.send(json.dumps({
            "type": "register_local",
            "client_id": LOCAL_MACHINE_ID
        }))
        
        print(f"🟢 Conectado al servidor como máquina local con ID: {LOCAL_MACHINE_ID}")
        print(f"📝 IMPORTANTE: Anota este ID para poder enviarle mensajes: {LOCAL_MACHINE_ID}")
        print(f"⏳ Esperando mensajes...\n")
        
        # Bucle continuo para recibir mensajes
        while True:
            message = await websocket.recv()
            data = json.loads(message)
            
            if data.get('type') == 'incoming_message':
                print("\n" + "="*50)
                print(f"📩 MENSAJE RECIBIDO:")
                print(f"De: {data.get('sender')}")
                print(f"Contenido: {data.get('content')}")
                print(f"Hora: {time.strftime('%H:%M:%S', time.localtime(data.get('timestamp', time.time())))}")
                print("="*50 + "\n")
                
                # Aquí puedes ejecutar alguna acción al recibir el mensaje
                # Por ejemplo: os.system("start notepad.exe") # Abre el Notepad en Windows

# Manejo de reconexión automática
async def maintain_connection():
    while True:
        try:
            await listen_for_messages()
        except websockets.ConnectionClosed:
            print("⚠️ Conexión cerrada. Intentando reconectar en 5 segundos...")
            await asyncio.sleep(5)
        except Exception as e:
            print(f"❌ Error: {e}. Intentando reconectar en 5 segundos...")
            await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(maintain_connection())
    except KeyboardInterrupt:
        print("\n👋 Desconectado por el usuario. Hasta pronto!")