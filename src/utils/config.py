import configparser
import os
from pathlib import Path

def load_configuration():
    """Carga la configuración desde el archivo config.ini"""
    config = configparser.ConfigParser()
    
    # Obtener ruta del archivo de configuración
    base_dir = Path(__file__).resolve().parent.parent.parent
    config_file = base_dir / 'config.ini'
    
    if config_file.exists():
        config.read(str(config_file))
    else:
        # Configuración por defecto
        config['WebSocket'] = {
            'server_url': 'ws://137.184.41.209:8765',
            'reconnect_delay': '5'
        }
        config['PowerFactory'] = {
            'path': r'C:\Program Files\DIgSILENT\PowerFactory 2024 SP5\Python\3.10',
            'project': 'IEEE33.IntPrj',
            'study_case_index': '0'
        }
        config['Paths'] = {
            'template_path': 'data\\relay_coordination_template.json'
        }
        config['MongoDB'] = {
            'uri': 'mongodb+srv://garteagae:bRJ4MYxn0yegDmaY@tg.zyg0h.mongodb.net/',
            # 'uri': 'mongodb://admin:99Voo47h41l6ZEGl@energy.vlesim.com:27017/',
            'database': 'AdaptiveProtection'
        }
        config['Logging'] = {
            'level': 'INFO',
            'file': 'logs/powerfactory_client.log'
        }
        
        # Crear directorios necesarios
        logs_dir = base_dir / 'logs'
        data_dir = base_dir / 'data'
        
        logs_dir.mkdir(exist_ok=True)
        data_dir.mkdir(exist_ok=True)
        
        # Guardar configuración por defecto
        with open(config_file, 'w') as f:
            config.write(f)
    
    return config