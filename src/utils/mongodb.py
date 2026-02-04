import logging
import pymongo
from pymongo import MongoClient
from datetime import datetime
from bson import ObjectId

logger = logging.getLogger("powerfactory_client")

class MongoDBClient:
    """Cliente para interactuar con MongoDB"""
    
    def __init__(self, config):
        """Inicializar conexión a MongoDB"""
        self.uri = config['MongoDB']['uri']
        self.db_name = config['MongoDB']['database']
        self.client = None
        self.db = None
        self.connected = False
        
    def connect(self):
        """Establecer conexión a MongoDB"""
        if self.connected:
            return True
            
        try:
            self.client = MongoClient(self.uri)
            self.db = self.client[self.db_name]
            # Verificar conexión realizando una operación simple
            self.client.admin.command('ping')
            self.connected = True
            logger.info(f"Conexión establecida a MongoDB: {self.db_name}")
            
            # Inicializar colecciones
            self.initialize_collections()
            
            return True
        except Exception as e:
            logger.error(f"Error conectando a MongoDB: {e}")
            return False
    
    def disconnect(self):
        """Cerrar conexión a MongoDB"""
        if self.client:
            self.client.close()
            self.connected = False
            logger.info("Conexión a MongoDB cerrada")
    
    def initialize_collections(self):
        """Inicializar colecciones e índices en MongoDB"""
        try:
            # Crear colecciones si no existen
            collections = [
                "scenarios", "load_flow_results", "short_circuit_results", 
                "system_topology", "protection_settings"
            ]
            
            existing_collections = self.db.list_collection_names()
            
            for collection_name in collections:
                if collection_name not in existing_collections:
                    self.db.create_collection(collection_name)
                    logger.info(f"Colección '{collection_name}' creada")
            
            # Crear índices
            self.db.scenarios.create_index([("scenario_id", 1)], unique=True)
            self.db.load_flow_results.create_index([("scenario_id", 1)], unique=True)
            self.db.short_circuit_results.create_index([("scenario_id", 1)], unique=True)
            self.db.protection_settings.create_index([("scenario_id", 1)], unique=True)
            
            logger.info("Colecciones e índices inicializados correctamente")
            return True
        
        except Exception as e:
            logger.error(f"Error inicializando colecciones en MongoDB: {e}")
            return False
    
    def save_scenario(self, scenario_id, name, configuration, execution_time, status="completed", error=None, metadata=None):
        """Guardar información de un escenario"""
        if not self.connected and not self.connect():
            logger.error("No se pudo guardar escenario: sin conexión a MongoDB")
            return None
        
        try:
            collection = self.db.scenarios
            
            # Crear documento
            scenario_doc = {
                "scenario_id": scenario_id,
                "name": name,
                "timestamp": datetime.now(),
                "configuration": configuration,
                "execution_time": execution_time,
                "status": status,
                "error": error,
                "metadata": metadata or {}
            }
            
            # Buscar si ya existe un escenario con el mismo ID
            existing = collection.find_one({"scenario_id": scenario_id})
            
            if existing:
                # Actualizar escenario existente
                result = collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": scenario_doc}
                )
                logger.info(f"Escenario actualizado en MongoDB con ID: {existing['_id']}")
                return existing["_id"]
            else:
                # Insertar nuevo escenario
                result = collection.insert_one(scenario_doc)
                logger.info(f"Escenario guardado en MongoDB con ID: {result.inserted_id}")
                return result.inserted_id
        except Exception as e:
            logger.error(f"Error guardando escenario en MongoDB: {e}")
            return None
    
    def save_load_flow_results(self, scenario_id, lines_results, buses_results=None, summary=None):
        """Guardar resultados de flujo de carga"""
        if not self.connected and not self.connect():
            logger.error("No se pudo guardar resultados de flujo de carga: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.load_flow_results
            
            # Preparar totales y estadísticas
            if not summary:
                summary = self._calculate_load_flow_summary(lines_results)
            
            # Crear documento
            load_flow_doc = {
                "scenario_id": scenario_id,
                "timestamp": datetime.now(),
                "summary": summary,
                "lines": lines_results,
                "buses": buses_results or []
            }
            
            # Buscar si ya existen resultados para este escenario
            existing = collection.find_one({"scenario_id": scenario_id})
            
            if existing:
                # Actualizar resultados existentes
                result = collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": load_flow_doc}
                )
                logger.info(f"Resultados de flujo de carga actualizados en MongoDB para escenario: {scenario_id}")
                return existing["_id"]
            else:
                # Insertar nuevos resultados
                result = collection.insert_one(load_flow_doc)
                logger.info(f"Resultados de flujo de carga guardados en MongoDB con ID: {result.inserted_id}")
                return result.inserted_id
        except Exception as e:
            logger.error(f"Error guardando resultados de flujo de carga en MongoDB: {e}")
            return None
    
    def _calculate_load_flow_summary(self, lines_results):
        """Calcular estadísticas resumidas de flujo de carga"""
        try:
            total_losses = 0
            max_loading = 0
            avg_loading = 0
            overloaded_lines = 0
            
            if not lines_results:
                return {
                    "total_losses_mw": 0,
                    "max_loading_percent": 0,
                    "avg_loading_percent": 0,
                    "overloaded_lines": 0
                }
            
            for line in lines_results:
                # Sumar pérdidas
                if 'losses_mw' in line and line['losses_mw'] is not None:
                    total_losses += line['losses_mw']
                
                # Evaluar carga
                if 'loading_percent' in line and line['loading_percent'] is not None:
                    loading = line['loading_percent']
                    avg_loading += loading
                    if loading > max_loading:
                        max_loading = loading
                    if loading > 100:
                        overloaded_lines += 1
            
            # Calcular promedio
            if len(lines_results) > 0:
                avg_loading = avg_loading / len(lines_results)
            
            return {
                "total_losses_mw": round(total_losses, 3),
                "max_loading_percent": round(max_loading, 2),
                "avg_loading_percent": round(avg_loading, 2),
                "overloaded_lines": overloaded_lines
            }
        except Exception as e:
            logger.error(f"Error calculando resumen de flujo de carga: {e}")
            return {
                "error": str(e)
            }
    
    def save_short_circuit_results(self, scenario_id, lines_data):
        """Guardar resultados de cortocircuito"""
        if not self.connected and not self.connect():
            logger.error("No se pudo guardar resultados de cortocircuito: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.short_circuit_results
            
            # Crear documento
            short_circuit_doc = {
                "scenario_id": scenario_id,
                "timestamp": datetime.now(),
                "lines": lines_data
            }
            
            # Buscar si ya existen resultados para este escenario
            existing = collection.find_one({"scenario_id": scenario_id})
            
            if existing:
                # Actualizar resultados existentes
                result = collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": short_circuit_doc}
                )
                logger.info(f"Resultados de cortocircuito actualizados en MongoDB para escenario: {scenario_id}")
                return existing["_id"]
            else:
                # Insertar nuevos resultados
                result = collection.insert_one(short_circuit_doc)
                logger.info(f"Resultados de cortocircuito guardados en MongoDB con ID: {result.inserted_id}")
                return result.inserted_id
        except Exception as e:
            logger.error(f"Error guardando resultados de cortocircuito en MongoDB: {e}")
            return None
    
    def save_protection_settings(self, scenario_id, relays_settings, coordination_pairs=None):
        """Guardar configuración de protecciones"""
        if not self.connected and not self.connect():
            logger.error("No se pudo guardar configuración de protecciones: sin conexión a MongoDB")
            return None
        
        try:
            collection = self.db.protection_settings
            
            # Crear documento
            protection_doc = {
                "scenario_id": scenario_id,
                "timestamp": datetime.now(),
                "relays": relays_settings,
                "coordination_pairs": coordination_pairs or []
            }
            
            # Buscar si ya existe una configuración para este escenario
            existing = collection.find_one({"scenario_id": scenario_id})
            
            if existing:
                # Actualizar configuración existente
                result = collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": protection_doc}
                )
                logger.info(f"Configuración de protecciones actualizada en MongoDB para escenario: {scenario_id}")
                return existing["_id"]
            else:
                # Insertar nueva configuración
                result = collection.insert_one(protection_doc)
                logger.info(f"Configuración de protecciones guardada en MongoDB con ID: {result.inserted_id}")
                return result.inserted_id
        except Exception as e:
            logger.error(f"Error guardando configuración de protecciones en MongoDB: {e}")
            return None
    
    def save_system_topology(self, nodes, lines, protection_devices=None):
        """Guardar información de topología del sistema"""
        if not self.connected and not self.connect():
            logger.error("No se pudo guardar topología del sistema: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.system_topology
            
            # Crear documento
            topology_doc = {
                "updated_at": datetime.now(),
                "nodes": nodes,
                "lines": lines,
                "protection_devices": protection_devices or []
            }
            
            # Buscar si ya existe una topología
            existing = collection.find_one({}, sort=[("updated_at", pymongo.DESCENDING)])
            
            if existing:
                # Actualizar topología existente
                result = collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": topology_doc}
                )
                logger.info(f"Topología del sistema actualizada en MongoDB")
                return existing["_id"]
            else:
                # Insertar nueva topología
                result = collection.insert_one(topology_doc)
                logger.info(f"Topología del sistema guardada en MongoDB con ID: {result.inserted_id}")
                return result.inserted_id
        except Exception as e:
            logger.error(f"Error guardando topología del sistema en MongoDB: {e}")
            return None
    
    def get_scenario(self, scenario_id):
        """Obtener información de un escenario"""
        if not self.connected and not self.connect():
            logger.error("No se pudo obtener escenario: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.scenarios
            scenario = collection.find_one({"scenario_id": scenario_id})
            return scenario
        except Exception as e:
            logger.error(f"Error obteniendo escenario de MongoDB: {e}")
            return None
    
    def get_load_flow_results(self, scenario_id):
        """Obtener resultados de flujo de carga para un escenario"""
        if not self.connected and not self.connect():
            logger.error("No se pudo obtener resultados de flujo de carga: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.load_flow_results
            results = collection.find_one({"scenario_id": scenario_id})
            return results
        except Exception as e:
            logger.error(f"Error obteniendo resultados de flujo de carga de MongoDB: {e}")
            return None
    
    def get_short_circuit_results(self, scenario_id):
        """Obtener resultados de cortocircuito para un escenario"""
        if not self.connected and not self.connect():
            logger.error("No se pudo obtener resultados de cortocircuito: sin conexión a MongoDB")
            return None
            
        try:
            collection = self.db.short_circuit_results
            results = collection.find_one({"scenario_id": scenario_id})
            return results
        except Exception as e:
            logger.error(f"Error obteniendo resultados de cortocircuito de MongoDB: {e}")
            return None