import asyncio
import logging
import sys
import os
from pathlib import Path
from src.utils.config import load_configuration
from src.core.websocket_client import WebSocketClient

# Configurar logging
def setup_logger():
    """Configurar y retornar el logger"""
    # Crear directorio de logs si no existe
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Crear logger
    logger = logging.getLogger("powerfactory_client")
    logger.setLevel(logging.INFO)
    
    # Evitar duplicación de handlers
    if logger.handlers:
        return logger
    
    # Formato común
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Handler para archivo
    file_handler = logging.FileHandler("logs/powerfactory_client.log")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Handler para consola
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger

# Configurar logger
logger = setup_logger()

async def main():
    """Función principal para iniciar el cliente"""
    client = None
    try:
        # Cargar configuración
        config = load_configuration()
        
        # Crear y ejecutar cliente WebSocket
        client = WebSocketClient(config)
        await client.start()
        
    except KeyboardInterrupt:
        logger.info("Cliente detenido por el usuario")
    except Exception as e:
        logger.error(f"Error fatal: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if client and hasattr(client, 'processor') and hasattr(client.processor, 'mongodb'):
            # Cerrar conexión a MongoDB
            client.processor.mongodb.disconnect()

if __name__ == "__main__":
    try:
        logger.info("Iniciando cliente PowerFactory WebSocket...")
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Error iniciando aplicación: {e}", exc_info=True)