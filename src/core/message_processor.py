import json
import logging
import time
from datetime import datetime
from src.core.powerfactory_controller import PowerFactoryController
from src.utils.mongodb import MongoDBClient
import os

logger = logging.getLogger("powerfactory_client")

class MessageProcessor:
    """Procesa mensajes recibidos e interactúa con PowerFactory"""
    
    def __init__(self, config):
        """Inicializar procesador de mensajes"""
        self.config = config
        self.pf_controller = PowerFactoryController(config)
        
        # Inicializar cliente MongoDB
        self.mongodb = MongoDBClient(config)
    
    async def initialize_powerfactory(self):
        """Inicializar PowerFactory"""
        # Inicializar MongoDB
        self.mongodb.connect()
        # Inicializar PowerFactory
        return await self.pf_controller.initialize()
    
    async def process_message(self, content):
        """Procesar mensaje recibido"""
        try:
            # Decodificar JSON
            data = json.loads(content)
            action = data.get('action', '').lower()
            
            logger.info(f"Procesando acción: {action}")
            
            # Manejar diferentes tipos de acciones
            if action == 'network_config':
                return await self._process_network_config(data)
            elif action == 'load_flow':
                return await self._process_load_flow()
            elif action == 'short_circuit':
                return await self._process_short_circuit(data)
            elif action == 'scenario':
                return await self._process_scenario(data)
            else:
                logger.warning(f"Acción desconocida: {action}")
                return {
                    'status': 'error',
                    'message': f"Acción desconocida: {action}"
                }
                
        except json.JSONDecodeError:
            logger.error("Contenido recibido no es JSON válido")
            return {
                'status': 'error',
                'message': "Contenido no es JSON válido"
            }
        except Exception as e:
            logger.error(f"Error procesando mensaje: {e}", exc_info=True)
            return {
                'status': 'error',
                'message': f"Error en procesamiento: {str(e)}"
            }
    
    async def _process_network_config(self, data):
        """Procesar configuración de red"""
        try:
            # Extraer datos de configuración
            config_data = data.get('data', {})
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Obtener nombre del escenario si se proporciona, o generar uno
            scenario_name = data.get('scenario', f"custom_{timestamp}")
            request_id = data.get('request_id', 'unknown')
            
            logger.info(f"Configurando red para escenario: {scenario_name}")
            start_time = time.time()
            
            # 1. Registrar escenario en MongoDB (inicial con estado 'in_progress')
            scenario_id = self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name=f"Escenario {scenario_name}",
                configuration=config_data,
                execution_time=0,
                status="in_progress",
                metadata={"request_id": request_id}
            )
            
            # 2. Configurar la red
            network_result = await self.pf_controller.configure_network(config_data, scenario_name)
            
            # 3. Ejecutar flujo de carga
            load_flow_result = await self.pf_controller.run_load_flow(scenario_name)
            
            # 4. Ejecutar cortocircuito en todas las líneas
            short_circuit_result = await self.pf_controller.run_short_circuit_all(scenario_name)
            
            # Calcular tiempo de ejecución
            execution_time = time.time() - start_time
            
            # 5. Actualizar escenario en MongoDB con estado 'completed'
            self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name=f"Escenario {scenario_name}",
                configuration=config_data,
                execution_time=round(execution_time, 2),
                status="completed",
                metadata={"request_id": request_id}
            )
            
            # 6. Guardar resultados en MongoDB
            self.mongodb.save_load_flow_results(
                scenario_id=scenario_name,
                lines_results=load_flow_result
            )
            
            self.mongodb.save_short_circuit_results(
                scenario_id=scenario_name,
                lines_data=short_circuit_result
            )
            
            # 7. Extraer y guardar información de topología
            topology = self._extract_topology_from_results(load_flow_result, short_circuit_result)
            if topology:
                self.mongodb.save_system_topology(**topology)
            
            return {
                'status': 'success',
                'message': "Red configurada y análisis completados correctamente",
                'data': {
                    'scenario': scenario_name,
                    'execution_time': round(execution_time, 2),
                    'mongodb_id': str(scenario_id) if scenario_id else None,
                    'summary': {
                        'network_elements': len(network_result),
                        'lines_analyzed': len(load_flow_result),
                        'short_circuit_cases': sum(1 for line in short_circuit_result.values() 
                                                if isinstance(line, dict) and 'scenarios' in line)
                    }
                }
            }
            
        except Exception as e:
            # Registrar error en MongoDB
            error_msg = str(e)
            if 'scenario_name' in locals():
                self.mongodb.save_scenario(
                    scenario_id=scenario_name,
                    name=f"Escenario {scenario_name} (error)",
                    configuration=config_data if 'config_data' in locals() else {},
                    execution_time=time.time() - start_time if 'start_time' in locals() else 0,
                    status="failed",
                    error=error_msg,
                    metadata={"request_id": request_id if 'request_id' in locals() else 'unknown'}
                )
                
            logger.error(f"Error procesando configuración de red: {error_msg}", exc_info=True)
            return {
                'status': 'error',
                'message': f"Error configurando red: {error_msg}"
            }
    
    def _extract_topology_from_results(self, load_flow_results, short_circuit_results):
        """Extraer información de topología a partir de los resultados"""
        try:
            nodes = []
            lines = []
            protection_devices = []
            
            # Extraer información de líneas del flujo de carga
            if load_flow_results and isinstance(load_flow_results, list):
                for line_result in load_flow_results:
                    if 'name' in line_result:
                        line_name = line_result['name']
                        
                        # Extraer nodos de extremos de la línea (asumiendo formato "LX-Y")
                        try:
                            if '-' in line_name:
                                parts = line_name.strip('L').split('-')
                                from_node = int(parts[0])
                                to_node = int(parts[1])
                                
                                # Añadir línea
                                lines.append({
                                    "id": line_name,
                                    "from_node": from_node,
                                    "to_node": to_node,
                                    "loading_percent": line_result.get('loading_percent', 0),
                                    "current_a": line_result.get('current_a', 0),
                                    "losses_mw": line_result.get('losses_mw', 0)
                                })
                                
                                # Añadir nodos si no existen
                                existing_nodes = [node['id'] for node in nodes]
                                if from_node not in existing_nodes:
                                    nodes.append({"id": from_node, "type": "bus", "connected_lines": [line_name]})
                                else:
                                    # Añadir a líneas conectadas
                                    for node in nodes:
                                        if node['id'] == from_node:
                                            if 'connected_lines' not in node:
                                                node['connected_lines'] = []
                                            if line_name not in node['connected_lines']:
                                                node['connected_lines'].append(line_name)
                                
                                if to_node not in existing_nodes:
                                    nodes.append({"id": to_node, "type": "bus", "connected_lines": [line_name]})
                                else:
                                    # Añadir a líneas conectadas
                                    for node in nodes:
                                        if node['id'] == to_node:
                                            if 'connected_lines' not in node:
                                                node['connected_lines'] = []
                                            if line_name not in node['connected_lines']:
                                                node['connected_lines'].append(line_name)
                        except:
                            # Si no se puede extraer nodos, continuar con la siguiente línea
                            continue
            
            # Extraer dispositivos de protección del cortocircuito
            if short_circuit_results and isinstance(short_circuit_results, dict):
                for line_name, line_data in short_circuit_results.items():
                    if isinstance(line_data, dict) and 'relays' in line_data:
                        relays = line_data['relays']
                        if isinstance(relays, list) and len(relays) >= 2:
                            # Añadir dispositivos de protección
                            protection_devices.append({
                                "id": relays[0],
                                "type": "overcurrent_relay",
                                "location": line_name,
                                "position": "from_node"
                            })
                            protection_devices.append({
                                "id": relays[1],
                                "type": "overcurrent_relay",
                                "location": line_name,
                                "position": "to_node"
                            })
            
            return {
                "nodes": nodes,
                "lines": lines,
                "protection_devices": protection_devices
            }
            
        except Exception as e:
            logger.error(f"Error extrayendo topología: {e}")
            return None
    
    async def _process_scenario(self, data):
        """Procesar solicitud de escenario predefinido"""
        try:
            # Obtener ID del escenario
            scenario_id = data.get('data', {}).get('scenario_id')
            if not scenario_id:
                return {
                    'status': 'error',
                    'message': "No se proporcionó ID de escenario"
                }
            
            # Convertir ID a string para el nombre del escenario
            scenario_name = f"scenario_{scenario_id}"
            logger.info(f"Procesando escenario: {scenario_name}")
            
            # Cargar configuración predefinida
            config_data = self._get_scenario_config(scenario_id)
            
            if not config_data:
                return {
                    'status': 'error',
                    'message': f"Escenario {scenario_id} no encontrado"
                }
            
            # Procesar la configuración (reutiliza la lógica existente)
            data['data'] = config_data
            data['scenario'] = scenario_name
            return await self._process_network_config(data)
            
        except Exception as e:
            logger.error(f"Error procesando escenario: {e}", exc_info=True)
            return {
                'status': 'error',
                'message': f"Error procesando escenario: {str(e)}"
            }
    
    def _get_scenario_config(self, scenario_id):
        """Obtener configuración para un escenario predefinido desde data/scenarios.json"""
        try:
            # Convertir a string ya que las claves en el JSON serán strings
            scenario_id = str(scenario_id)
            
            # Ruta al archivo JSON
            file_path = os.path.join("data", "scenarios.json")
            
            # Verificar si el archivo existe
            if not os.path.exists(file_path):
                logger.error(f"Archivo {file_path} no encontrado")
                return None
            
            # Leer el archivo JSON
            with open(file_path, 'r') as f:
                scenarios = json.load(f)
            
            # Verificar si el escenario existe
            if scenario_id in scenarios:
                return scenarios[scenario_id]
            else:
                logger.warning(f"Escenario {scenario_id} no encontrado en {file_path}")
                return None
                
        except json.JSONDecodeError:
            logger.error(f"Error decodificando JSON en {file_path}")
            return None
        except Exception as e:
            logger.error(f"Error obteniendo escenario desde {file_path}: {e}")
            return None
    
    async def _process_load_flow(self):
        """Procesar solicitud de flujo de carga"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            scenario_name = f"load_flow_{timestamp}"
            
            logger.info(f"Ejecutando flujo de carga, escenario: {scenario_name}")
            
            # Registrar escenario en MongoDB
            scenario_id = self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name="Flujo de carga individual",
                configuration={},
                execution_time=0,
                status="in_progress"
            )
            
            start_time = time.time()
            
            # Ejecutar flujo de carga
            results = await self.pf_controller.run_load_flow()
            
            # Calcular tiempo de ejecución
            execution_time = time.time() - start_time
            
            # Actualizar escenario en MongoDB
            self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name="Flujo de carga individual",
                configuration={},
                execution_time=round(execution_time, 2),
                status="completed"
            )
            
            # Guardar resultados en MongoDB
            self.mongodb.save_load_flow_results(
                scenario_id=scenario_name,
                lines_results=results
            )
            
            return {
                'status': 'success',
                'message': "Flujo de carga completado correctamente",
                'data': {
                    'scenario': scenario_name,
                    'execution_time': round(execution_time, 2),
                    'mongodb_id': str(scenario_id) if scenario_id else None,
                    'summary': {
                        'lines_analyzed': len(results)
                    }
                }
            }
            
        except Exception as e:
            error_msg = str(e)
            # Registrar error en MongoDB
            if 'scenario_name' in locals():
                self.mongodb.save_scenario(
                    scenario_id=scenario_name,
                    name="Flujo de carga individual (error)",
                    configuration={},
                    execution_time=time.time() - start_time if 'start_time' in locals() else 0,
                    status="failed",
                    error=error_msg
                )
                
            logger.error(f"Error procesando flujo de carga: {error_msg}", exc_info=True)
            return {
                'status': 'error',
                'message': f"Error en flujo de carga: {error_msg}"
            }
    
    async def _process_short_circuit(self, data):
        """Procesar solicitud de cortocircuito"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Verificar si se solicita para una línea específica
            line_id = data.get('data', {}).get('line_id')
            
            if line_id:
                scenario_name = f"short_circuit_{line_id}_{timestamp}"
                logger.info(f"Ejecutando cortocircuito en línea: {line_id}, escenario: {scenario_name}")
            else:
                scenario_name = f"short_circuit_all_{timestamp}"
                logger.info(f"Ejecutando cortocircuito en todas las líneas, escenario: {scenario_name}")
            
            # Registrar escenario en MongoDB
            scenario_id = self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name=f"Cortocircuito {'línea '+line_id if line_id else 'todas las líneas'}",
                configuration={"line_id": line_id} if line_id else {},
                execution_time=0,
                status="in_progress"
            )
            
            start_time = time.time()
            
            # Ejecutar cortocircuito
            if line_id:
                results = await self.pf_controller.run_short_circuit(line_id)
            else:
                results = await self.pf_controller.run_short_circuit_all()
            
            # Calcular tiempo de ejecución
            execution_time = time.time() - start_time
            
            # Actualizar escenario en MongoDB
            self.mongodb.save_scenario(
                scenario_id=scenario_name,
                name=f"Cortocircuito {'línea '+line_id if line_id else 'todas las líneas'}",
                configuration={"line_id": line_id} if line_id else {},
                execution_time=round(execution_time, 2),
                status="completed"
            )
            
            # Guardar resultados en MongoDB
            self.mongodb.save_short_circuit_results(
                scenario_id=scenario_name,
                lines_data=results
            )
                
            return {
                'status': 'success',
                'message': "Análisis de cortocircuito completado correctamente",
                'data': {
                    'scenario': scenario_name,
                    'execution_time': round(execution_time, 2),
                    'mongodb_id': str(scenario_id) if scenario_id else None
                }
            }
            
        except Exception as e:
            error_msg = str(e)
            # Registrar error en MongoDB
            if 'scenario_name' in locals():
                self.mongodb.save_scenario(
                    scenario_id=scenario_name,
                    name=f"Cortocircuito {'línea '+line_id if 'line_id' in locals() and line_id else 'todas las líneas'} (error)",
                    configuration={"line_id": line_id} if 'line_id' in locals() and line_id else {},
                    execution_time=time.time() - start_time if 'start_time' in locals() else 0,
                    status="failed",
                    error=error_msg
                )
                
            logger.error(f"Error procesando cortocircuito: {error_msg}", exc_info=True)
            return {
                'status': 'error',
                'message': f"Error en cortocircuito: {error_msg}"
            }