# ⚡️ PowerFactory-WebSocket-API

![DIgSILENT PowerFactory](https://img.shields.io/badge/DIgSILENT-PowerFactory-blue)
![WebSockets](https://img.shields.io/badge/Protocol-WebSockets-brightgreen)
![Python 3.7+](https://img.shields.io/badge/Python-3.7+-yellow)

---

## **Descripción**

API basada en WebSockets para controlar **DIgSILENT PowerFactory** remotamente.  
Permite configurar redes eléctricas, ejecutar análisis y obtener resultados vía mensajes JSON.

Este proyecto implementa una **API basada en WebSocket** para integrar y controlar PowerFactory desde aplicaciones externas, permitiendo automatizar simulaciones eléctricas y compartir resultados en tiempo real.

**Funciones principales:**
- Ejecutar estudios de **Flujo de Carga (Load Flow)**.
- Simular **Cortocircuitos**.
- Realizar **Coordinación de Protecciones**.
- Gestionar diferentes **escenarios de red**.
- Guardar y recuperar resultados desde **MongoDB**.

Está diseñado como un **middleware** que conecta PowerFactory con aplicaciones clientes mediante WebSocket.

---

## **Estructura del proyecto**

```
PowerFactory-WebSocket-API-main/
│── main.py                         # Punto de entrada, arranca servidor y WS
│── config.py                       # Configuración de rutas y parámetros
│── config.ini                      # Configuración editable (IP, puertos, DB…)
│── requirements.txt                 # Dependencias Python
│── README.md                        # Documentación del proyecto
│
├── src/
│   ├── core/
│   │   ├── websocket_client.py          # Cliente WS
│   │   ├── powerfactory_controller.py   # Control y ejecución en PowerFactory
│   │   ├── message_processor.py         # Procesamiento de mensajes WS
│   │   └── __init__.py
│   │
│   ├── utils/
│   │   ├── config.py                    # Gestión de config
│   │   ├── mongodb.py                   # Conexión a MongoDB
│   │   ├── logger.py                    # Logging
│   │   └── __init__.py
│   │
│   └── operations/
│       ├── short_circuit.py             # Simulación de cortocircuitos
│       ├── load_flow.py                  # Simulación de flujo de carga
│       ├── network_config.py             # Configuración de red
│       └── __init__.py
│
├── test/
│   ├── receptor.py                       # Cliente WS de prueba
│   ├── mongo.py                          # Pruebas conexión MongoDB
│   ├── websocket.ipynb                   # Notebook de prueba WS
│   ├── short_circuit_results_scenario1.json # Ejemplo resultados CC
│   ├── test.ipynb                         # Pruebas generales
│
├── results/                               # Resultados de simulación
│   ├── load_flow_scenario_1_*.json
│   └── .gitkeep
│
├── data/
│   ├── scenarios.json                     # Escenarios configurados
│   ├── relay_coordination_template.json   # Config plantilla protección
│
├── logs/
│   ├── powerfactory_client.log            # Log de ejecución
│   └── .gitkeep
```

---

## **Componentes principales**

### **1. main.py**

Punto de entrada principal del sistema.

**Responsabilidades:**
- Cargar configuración desde `config.ini` usando `src/utils/config.py`.
- Iniciar el cliente WebSocket (`src/core/websocket_client.py`).
- Inicializar conexión con PowerFactory (`src/core/powerfactory_controller.py`).
- Coordinar el procesamiento de mensajes entrantes y salientes.

**Ejemplo de uso:**
```python
from src.core.websocket_client import WebSocketClient
from src.core.powerfactory_controller import PowerFactoryController
from src.utils.config import load_config

config = load_config("config.ini")
pf = PowerFactoryController(config)
ws = WebSocketClient(config["websocket_url"], pf)
ws.run_forever()
```

**Flujo típico:**
1. Ejecutar `python main.py`.
2. El WebSocket escucha mensajes JSON.
3. Al recibir un comando, se invoca el método correspondiente del controlador.
4. Se devuelven resultados en JSON y/o se guardan en MongoDB.

---

### **2. src/core/powerfactory_controller.py**

Interfaz directa con la API Python de **DIgSILENT PowerFactory**.

**Funciones clave:**
- Cargar proyectos y escenarios.
- Ejecutar **Load Flow** para obtener tensiones, corrientes, potencias y pérdidas.
- Ejecutar **Short Circuit** para diferentes tipos de falla.
- Exportar resultados en JSON para posterior análisis o almacenamiento.

**Ejemplo de formato de salida:**
```json
{
  "scenario": "scenario1",
  "type": "load_flow",
  "results": [
    {"bus": "Bus1", "voltage_kV": 13.8, "angle_deg": 0, "loading_percent": 75.3}
  ]
}
```

---

### **3. src/core/websocket_client.py**

Cliente **WebSocket** encargado de la comunicación en tiempo real.

**Características:**
- Conexión a servidor WS usando URL definida en `config.ini`.
- Escucha de comandos JSON, por ejemplo:
```json
{"action": "run_load_flow", "scenario": "scenario1"}
```
- Llamada al `message_processor` para despachar acciones.
- Envío de resultados en tiempo real al cliente WS.

---

### **4. src/core/message_processor.py**

Interpreta mensajes recibidos por WebSocket y llama a funciones del `PowerFactoryController`.

**Proceso:**
1. Lee el campo `action`.
2. Valida parámetros.
3. Llama el método correspondiente (Load Flow, Short Circuit, etc.).
4. Retorna datos listos para envío.

---

### **5. src/utils/mongodb.py**

Módulo para persistencia en **MongoDB**.

**Funciones:**
- Conexión a base de datos.
- Guardado de resultados con metadatos (tipo de estudio, fecha, escenario).
- Recuperación filtrada por escenario, tipo y rango de fechas.

**Ejemplo de uso:**
```python
save_result("load_flow", "scenario1", {"bus": "Bus1", "voltage": 13.8})
results = get_results("scenario1", simulation_type="short_circuit")
```

---

### **6. src/operations/**
Contiene la lógica de cálculo para diferentes estudios eléctricos.

- **load_flow.py** → Ejecuta el cálculo de flujo de carga.
- **short_circuit.py** → Ejecuta simulación de cortocircuito.
- **network_config.py** → Cambia estados y configuraciones de la red (interruptores, generadores, etc.).

### **7. network config**

Este módulo implementa funciones para **modificar la configuración de la red eléctrica** dentro de PowerFactory, permitiendo alterar el estado operativo de equipos y elementos de la topología del sistema desde una orden recibida vía WebSocket o script interno.

**Funciones principales:**
- **Control de interruptores y seccionadores:**
  - Abrir/cerrar interruptores individuales.
  - Cambiar el estado de seccionadores para reconfigurar el flujo de energía.
- **Gestión de elementos activos:**
  - Encender/apagar generadores.
  - Conectar/desconectar cargas.
  - Activar o desactivar líneas y transformadores.
- **Cambio de topología de red:**
  - Reestructurar conexiones entre barras o áreas.
  - Simular maniobras de mantenimiento o contingencias (N-1).
- **Aplicación de cambios a escenarios:**
  - Los cambios pueden aplicarse a un escenario específico de estudio.
  - Permite configurar el estado antes de un cálculo de flujo de carga o de cortocircuito.
  
**Flujo típico de uso:**
1. El WebSocket recibe un comando como:
    ```json
    {
      "action": "update_network_config",
      "scenario": "scenario1",
      "operations": [
        {"type": "switch", "element": "SW1", "state": "open"},
        {"type": "generator", "element": "GEN2", "state": "off"}
      ]
    }
    ```
2. `message_processor.py` interpreta el mensaje y llama a las funciones de `network_config.py`.
3. El módulo ejecuta las órdenes sobre el modelo abierto en PowerFactory.
4. Opcionalmente se guarda el nuevo estado como parte del escenario.

---

## **Flujo de trabajo**

1. **Inicio**:
   - `main.py` carga configuraciones y conecta a PowerFactory.
2. **Conexión WS**:
   - Se conecta al servidor WebSocket especificado.
3. **Recepción de comando**:
   - Por ejemplo: `"run_short_circuit"` con escenario X.
4. **Ejecución en PowerFactory**:
   - Se lanza la simulación correspondiente.
5. **Resultados**:
   - Se guardan en `/results`.
   - Se envían al servidor WS.
   - Se almacenan en MongoDB (opcional).

---

## **Diagrama de arquitectura**

```
       ┌────────────────┐
       │  Cliente WS     │
       │ (App externa)   │
       └───────▲─────────┘
               │ WebSocket JSON
               ▼
       ┌───────────────────────────┐
       │  WebSocket Client          │
       │ (websocket_client.py)      │
       └───────▲───────────┬───────┘
               │            │
               │            │ Llama métodos
               │            ▼
       ┌───────────────────────────┐
       │ PowerFactory Controller    │
       │ (powerfactory_controller)  │
       └───────▲───────────┬───────┘
               │            │ Ejecuta simulaciones
               │            ▼
       ┌───────────────────────────┐
       │ DIgSILENT PowerFactory     │
       └───────────────────────────┘
               │
               │ Guarda resultados
               ▼
       ┌───────────────────────────┐
       │ MongoDB (Histórico)        │
       └───────────────────────────┘
```

---

## **Dependencias**
En `requirements.txt` se incluyen, entre otras:
- `websocket-client` → Cliente de WebSockets.
- `pymongo` → Conexión con MongoDB.
- `configparser` → Lectura de configuración.
- `pandas`, `numpy` → Procesamiento de datos.
- **API Python de PowerFactory**.

---

## **Archivos de prueba**
En `/test/` se incluyen:
- `receptor.py` → Cliente WS de ejemplo.
- `mongo.py` → Prueba de conexión y guardado en Mongo.
- `websocket.ipynb` → Ejemplos en Jupyter.
- Resultados `.json` de ejemplo.

---

## **Licencia**
Este código está orientado a integraciones con **DIgSILENT PowerFactory**, cuyo uso está sujeto a sus licencias comerciales.  
Verifica los términos de DIgSILENT antes de usar en producción.

