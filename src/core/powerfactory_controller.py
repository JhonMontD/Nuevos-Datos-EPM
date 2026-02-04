import logging
import asyncio
import sys
import os
import json
from pathlib import Path
from datetime import datetime

logger = logging.getLogger("powerfactory_client")

class PowerFactoryController:
    """Controlador para interactuar con DIgSILENT PowerFactory"""
    
    def __init__(self, config):
        """Inicializar controlador"""
        self.config = config
        self.pf_path = config['PowerFactory']['path']
        self.project_name = config['PowerFactory']['project']
        
        # Usar índice del caso de estudio (por defecto 0)
        self.study_case_index = 0
        if 'study_case_index' in config['PowerFactory']:
            try:
                self.study_case_index = int(config['PowerFactory']['study_case_index'])
            except ValueError:
                logger.warning("Valor inválido para study_case_index, usando 0 por defecto")
        
        self.app = None
        self.study_case = None
        self.initialized = False
        
        # Carpeta para resultados
        results_folder = Path("results")
        results_folder.mkdir(exist_ok=True)
        
        # Mapeo de elementos a sus buses e interruptores
        self.network_elements = {
            "External_Grid": {"bus": "1", "switch": "Cub_1"},
            "PV": {"bus": "15", "switch": "Cub_8"},
            "EV1_Full_charge": {"bus": "7", "switch": "Cub_7"},
            "EV1_Half_charge": {"bus": "7", "switch": "Cub_9"},
            "EV1_Full_discharge": {"bus": "7", "switch": "Cub_8"},
            "EV1_Half_discharge": {"bus": "7", "switch": "Cub_10"},
            "EV2_Full_charge": {"bus": "30", "switch": "Cub_10"},
            "EV2_Half_charge": {"bus": "30", "switch": "Cub_11"},
            "EV2_Full_discharge": {"bus": "30", "switch": "Cub_12"},
            "EV2_Half_discharge": {"bus": "30", "switch": "Cub_13"}
        }
        
        # Compatibilidad con nombres alternativos
        self.element_aliases = {
            "EV_I_Full_Charge": "EV1_Full_charge",
            "EV_I_Half_Charge": "EV1_Half_charge",
            "EV_I_Full_Discharge": "EV1_Full_discharge",
            "EV_I_Half_Discharge": "EV1_Half_discharge",
            "EV_II_Full_Charge": "EV2_Full_charge",
            "EV_II_Half_Charge": "EV2_Half_charge",
            "EV_II_Full_Discharge": "EV2_Full_discharge",
            "EV_II_Half_Discharge": "EV2_Half_discharge"
        }
    
    async def initialize(self):
        """Inicializar PowerFactory y cargar proyecto"""
        if self.initialized:
            logger.debug("PowerFactory ya está inicializado")
            return True
        
        try:
            logger.info("Iniciando PowerFactory...")
            
            # Configurar ruta de PowerFactory
            if self.pf_path not in sys.path:
                sys.path.append(self.pf_path)
                os.environ['PATH'] = os.environ['PATH'] + ';' + self.pf_path
            
            # Importar PowerFactory
            import powerfactory
            
            # Obtener aplicación
            self.app = powerfactory.GetApplicationExt()
            if not self.app:
                logger.error("No se pudo obtener la aplicación PowerFactory")
                return False
            
            # Activar proyecto
            result = self.app.ActivateProject(self.project_name)
            if result != 0:
                logger.error(f"Error activando proyecto '{self.project_name}': código {result}")
                return False
            
            logger.info(f"Proyecto '{self.project_name}' activado correctamente")
            
            # Obtener carpeta de casos de estudio
            study_case_folder = self.app.GetProjectFolder("study")
            if not study_case_folder:
                logger.error("No se pudo obtener carpeta de casos de estudio")
                return False
            
            # Obtener casos de estudio
            study_cases = study_case_folder.GetContents('*.IntCase', 0)
            if not study_cases:
                logger.error("No se encontraron casos de estudio")
                return False
            
            # Verificar que el índice sea válido
            if len(study_cases) <= self.study_case_index:
                logger.error(f"No hay suficientes casos de estudio. Se requiere al menos {self.study_case_index+1}, pero hay {len(study_cases)}")
                return False
                
            # Usar el caso de estudio según el índice especificado
            self.study_case = study_cases[self.study_case_index]
            
            logger.info(f"Usando caso de estudio: {self.study_case.loc_name}")
            
            # Activar caso de estudio
            result = self.study_case.Activate()
            # NOTA: En algunos casos, un código de resultado 1 es aceptable para Activate()
            
            logger.info(f"Caso de estudio '{self.study_case.loc_name}' activado")
            
            # PowerFactory inicializado correctamente
            self.initialized = True
            return True
            
        except ImportError as e:
            logger.error(f"Error importando PowerFactory: {e}")
            return False
        except Exception as e:
            logger.error(f"Error inicializando PowerFactory: {e}", exc_info=True)
            return False
    
    async def configure_network(self, configuration, scenario_name=None):
        """Configurar elementos de la red"""
        if not self.initialized and not await self.initialize():
            raise Exception("PowerFactory no está inicializado")
        
        results = {}
        
        try:
            self.app.PrintInfo('=== CONFIGURANDO ELEMENTOS DE RED ===')
            
            # Iterar sobre la configuración
            for element_name, element_state in configuration.items():
                # Verificar si es un alias o nombre directo
                if element_name in self.element_aliases:
                    actual_name = self.element_aliases[element_name]
                else:
                    actual_name = element_name
                
                # Verificar si el elemento existe en la configuración
                if actual_name in self.network_elements:
                    element_info = self.network_elements[actual_name]
                    
                    # Obtener bus y switch
                    bus_id = element_info["bus"]
                    switch_id = element_info["switch"]
                    
                    # Log e información
                    action = "conectar" if element_state else "desconectar"
                    logger.info(f"Intentando {action} el elemento '{actual_name}' (Bus {bus_id}, Switch {switch_id})")
                    self.app.PrintInfo(f"Intentando {action} el elemento '{actual_name}' (Bus {bus_id}, Switch {switch_id})")
                    
                    # Buscar el terminal (bus) correspondiente
                    terminals = self.app.GetCalcRelevantObjects('*.ElmTerm')
                    terminal_found = None
                    
                    for terminal in terminals:
                        if terminal.loc_name == bus_id:
                            terminal_found = terminal
                            break
                    
                    if not terminal_found:
                        error_msg = f"No se encontró el terminal/bus {bus_id}"
                        logger.warning(error_msg)
                        self.app.PrintError(error_msg)
                        results[actual_name] = {"configured": False, "error": error_msg}
                        continue
                    
                    logger.debug(f"Terminal encontrado: {terminal_found.loc_name}")
                    
                    # Buscar el interruptor correspondiente
                    switches = self.app.GetCalcRelevantObjects('*.StaCubic')
                    terminal_switches = []
                    
                    # Estrategia 1: Buscar interruptores conectados al terminal con el nombre correcto
                    for switch in switches:
                        if (hasattr(switch, 'obj_bus') and 
                            switch.obj_bus == terminal_found and 
                            switch.loc_name == switch_id):
                            terminal_switches.append(switch)
                    
                    # Estrategia 2: Buscar en los contenidos del terminal
                    if not terminal_switches:
                        logger.debug("Buscando mediante estrategia alternativa...")
                        contents = terminal_found.GetContents()
                        for obj in contents:
                            if (hasattr(obj, 'GetClassName') and 
                                obj.GetClassName() == 'StaCubic' and 
                                obj.loc_name == switch_id):
                                terminal_switches.append(obj)
                    
                    # Estrategia 3: Buscar solo por nombre
                    if not terminal_switches:
                        logger.debug("Buscando interruptor solo por nombre...")
                        for switch in switches:
                            if switch.loc_name == switch_id:
                                terminal_switches.append(switch)
                    
                    if not terminal_switches:
                        error_msg = f"No se encontró el interruptor {switch_id} para el elemento {actual_name}"
                        logger.warning(error_msg)
                        self.app.PrintError(error_msg)
                        results[actual_name] = {"configured": False, "error": error_msg}
                        continue
                    
                    # Seleccionar el primer interruptor encontrado
                    switch = terminal_switches[0]
                    logger.debug(f"Interruptor encontrado: {switch.loc_name}")
                    
                    # Verificar estado actual
                    current_status = switch.IsClosed() if hasattr(switch, 'IsClosed') else not switch.outserv
                    state_text = "Cerrado" if current_status else "Abierto"
                    logger.debug(f"Estado actual del interruptor: {state_text}")
                    
                    success = False
                    
                    # Ejecutar acción correspondiente
                    if element_state:  # Cerrar interruptor (conectar elemento)
                        if current_status:
                            logger.debug("El interruptor ya está cerrado. No se requiere acción.")
                            success = True
                        else:
                            try:
                                # Intento 1: Usar SwitchOn
                                if hasattr(switch, 'SwitchOn'):
                                    switch.SwitchOn()
                                    logger.info("Interruptor cerrado usando el método SwitchOn()")
                                    success = True
                                # Intento 2: Establecer outserv=0
                                else:
                                    switch.outserv = 0
                                    logger.info("Interruptor cerrado usando outserv=0")
                                    success = True
                            except Exception as e:
                                error_msg = f"Error cerrando interruptor: {e}"
                                logger.error(error_msg)
                                self.app.PrintError(error_msg)
                    else:  # Abrir interruptor (desconectar elemento)
                        if not current_status:
                            logger.debug("El interruptor ya está abierto. No se requiere acción.")
                            success = True
                        else:
                            try:
                                # Intento 1: Usar SwitchOff
                                if hasattr(switch, 'SwitchOff'):
                                    switch.SwitchOff()
                                    logger.info("Interruptor abierto usando el método SwitchOff()")
                                    success = True
                                # Intento 2: Establecer outserv=1
                                else:
                                    switch.outserv = 1
                                    logger.info("Interruptor abierto usando outserv=1")
                                    success = True
                            except Exception as e:
                                error_msg = f"Error abriendo interruptor: {e}"
                                logger.error(error_msg)
                                self.app.PrintError(error_msg)
                    
                    # Verificar resultado final
                    new_status = switch.IsClosed() if hasattr(switch, 'IsClosed') else not switch.outserv
                    new_state = "Cerrado" if new_status else "Abierto"
                    logger.info(f"Estado final del interruptor: {new_state}")
                    
                    # Actualizar resultados
                    if (element_state and new_status) or (not element_state and not new_status):
                        logger.info(f"Operación exitosa: El interruptor está {new_state}")
                        results[actual_name] = {
                            "configured": True, 
                            "state": element_state, 
                            "switch_state": new_state
                        }
                    else:
                        error_msg = f"El interruptor no cambió al estado esperado"
                        logger.warning(error_msg)
                        results[actual_name] = {
                            "configured": False, 
                            "error": error_msg,
                            "current_state": new_state
                        }
                else:
                    error_msg = f"Elemento desconocido: {element_name}"
                    logger.warning(error_msg)
                    self.app.PrintError(error_msg)
                    results[element_name] = {"configured": False, "error": error_msg}
            
            # Actualizar la red
            self.app.EchoOff()
            self.app.ResetCalculation()
            self.app.EchoOn()
            logger.info("Cálculos reiniciados")
            
            # Mensaje final
            self.app.PrintInfo("=== CONFIGURACIÓN DE RED COMPLETADA ===")
            
            return results
            
        except Exception as e:
            logger.error(f"Error configurando la red: {e}", exc_info=True)
            self.app.PrintError(f"Error configurando la red: {str(e)}")
            raise
    
    async def run_load_flow(self, scenario_name=None):
        """Ejecutar flujo de carga"""
        if not self.initialized and not await self.initialize():
            raise Exception("PowerFactory no está inicializado")
        
        try:
            self.app.PrintInfo("=== EJECUTANDO FLUJO DE CARGA ===")
            logger.info("Ejecutando flujo de carga")
            
            # Obtener objeto de cálculo de flujo de carga
            ldf = self.app.GetFromStudyCase("ComLdf")
            if not ldf:
                error_msg = "No se pudo obtener objeto ComLdf"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            # Configurar opciones
            ldf.iopt_net = 0  # Balanceado
            
            # Ejecutar flujo de carga
            result = ldf.Execute()
            # Verificar el resultado
            if result != 0:
                error_msg = f"Error ejecutando flujo de carga: código {result}"
                logger.error(error_msg)
                self.app.PrintError(error_msg)
                raise Exception(error_msg)
            
            logger.info("Flujo de carga ejecutado correctamente")
            self.app.PrintInfo("Flujo de carga completado correctamente")
            
            # Obtener resultados de líneas
            lines = self.app.GetCalcRelevantObjects("*.ElmLne")
            if not lines:
                logger.warning("No se encontraron líneas en el modelo")
                return []
            
            # Recopilar resultados
            results = []
            for line in lines:
                name = line.loc_name
                current = line.GetAttribute("m:I:bus1")
                loading = line.GetAttribute("c:loading")
                losses = line.GetAttribute("c:Losses")
                
                results.append({
                    "name": name,
                    "current_a": current,
                    "loading_percent": loading,
                    "losses_mw": losses
                })
            
            logger.info(f"Resultados recopilados para {len(results)} líneas")
            
            # Guardar resultados en archivo JSON si se proporciona nombre de escenario
            if scenario_name:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"results/load_flow_{scenario_name}_{timestamp}.json"
                
                with open(filename, 'w') as f:
                    json.dump(results, f, indent=4)
                
                logger.info(f"Resultados de flujo de carga guardados en: {filename}")
                self.app.PrintInfo(f"Resultados guardados en: {filename}")
            
            return results
            
        except Exception as e:
            logger.error(f"Error en flujo de carga: {e}", exc_info=True)
            self.app.PrintError(f"Error en flujo de carga: {str(e)}")
            raise
    
    async def run_short_circuit(self, line_id, scenario_name=None):
        """Ejecutar cortocircuito en una línea específica"""
        if not self.initialized and not await self.initialize():
            raise Exception("PowerFactory no está inicializado")
        
        try:
            logger.info(f"Ejecutando análisis de corto circuito en línea: {line_id}")
            self.app.PrintInfo(f"=== EJECUTANDO CORTOCIRCUITO EN {line_id} ===")
            
            # Buscar la línea
            lines = self.app.GetCalcRelevantObjects(f"{line_id}.ElmLne")
            if not lines:
                error_msg = f"No se encontró la línea {line_id}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            line = lines[0]
            
            # Obtener objeto de cortocircuito
            sc = self.app.GetFromStudyCase("ComShc")
            if not sc:
                error_msg = "No se pudo obtener objeto ComShc"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            # Configurar cortocircuito
            sc.shcobj = line
            sc.iopt_shc = 0  # Cortocircuito trifásico
            sc.iopt_mde = 3  # Método completo
            sc.iopt_allbus = 0  # No considerar todos los buses
            sc.iopt_loc = 1  # Ubicación de falla
            
            # Posiciones de falla a analizar
            positions = [10, 90]
            position_results = {}
            
            for position in positions:
                # Configurar posición
                sc.ppro = position
                
                # Ejecutar cortocircuito
                result = sc.Execute()
                if result != 0:
                    logger.warning(f"Error ejecutando cortocircuito para posición {position}: código {result}")
                    continue
                
                # Obtener resultados
                Ikss_bus1 = line.GetAttribute("m:Ikss:bus1")
                Ikss_bus2 = line.GetAttribute("m:Ikss:bus2")
                
                position_results[str(position)] = {
                    "short_circuit_current_bus1_ka": Ikss_bus1,
                    "short_circuit_current_bus2_ka": Ikss_bus2
                }
            
            # Obtener resultados adicionales
            v1pu = line.GetAttribute("m:u1pu")
            v2pu = line.GetAttribute("m:u2pu")
            
            # Preparar resultados completos
            results = {
                "line": line.loc_name,
                "voltage_at_bus1_pu": v1pu,
                "voltage_at_bus2_pu": v2pu,
                "positions": position_results
            }
            
            logger.info(f"Cortocircuito completado para línea {line_id}")
            self.app.PrintInfo(f"Cortocircuito completado para línea {line_id}")
            
            return results
            
        except Exception as e:
            logger.error(f"Error en cortocircuito: {e}", exc_info=True)
            self.app.PrintError(f"Error en cortocircuito: {str(e)}")
            raise
    
    async def run_short_circuit_all(self, scenario_name=None):
        """Ejecutar cortocircuito en todas las líneas"""
        if not self.initialized and not await self.initialize():
            raise Exception("PowerFactory no está inicializado")
        
        try:
            # Crear diccionario para almacenar resultados
            results_dict = {}
            
            # Buscar la plantilla de relay coordination
            template_path = r"data\relay_coordination_template.json"
            
            if os.path.exists(template_path):
                try:
                    with open(template_path, 'r') as file:
                        relay_config = json.load(file)
                    self.app.PrintInfo(f"Plantilla cargada desde: {template_path}")
                except Exception as e:
                    logger.error(f"Error cargando plantilla: {e}")
                    raise Exception(f"Error cargando plantilla: {e}")
            else:
                logger.error(f"No se encontró el archivo de plantilla en: {template_path}")
                raise Exception(f"No se encontró el archivo de plantilla en: {template_path}")
            
            self.app.PrintInfo("=== EJECUTANDO ANÁLISIS DE CORTOCIRCUITO EN TODAS LAS LÍNEAS ===")
            logger.info("Ejecutando análisis de cortocircuito en todas las líneas")
            
            # Obtener objeto para cálculo de cortocircuito
            sc = self.app.GetFromStudyCase("ComShc")
            if not sc:
                raise Exception("No se pudo obtener objeto ComShc")
            
            # Configurar parámetros del cálculo de cortocircuito
            sc.iopt_mde = 3  # Método completo
            sc.iopt_allbus = 0  # No considerar todos los buses
            sc.iopt_loc = 1  # Ubicación de falla
            
            # Posiciones de falla a analizar
            positions = [10, 90]
            
            # Procesar cada línea definida en la plantilla
            for line_name, line_data in relay_config.items():
                # Inicializar estructura para esta línea
                results_dict[line_name] = {
                    "nodes": line_data["nodes"].copy(),
                    "relays": line_data["relays"].copy(),
                    "scenarios": {}
                }
                
                # Buscar la línea en el modelo
                lines = self.app.GetCalcRelevantObjects(f"{line_name}.ElmLne")
                if not lines or len(lines) == 0:
                    logger.warning(f"No se encontró la línea {line_name} en el modelo")
                    continue
                
                line = lines[0]
                
                # Procesar cada posición para esta línea
                for position in positions:
                    position_str = str(position)
                    
                    # Verificar si esta posición existe en la config para esta línea
                    if position_str not in line_data.get('scenarios', {}):
                        continue
                    
                    # Configurar la falla
                    sc.shcobj = line
                    sc.ppro = position
                    result = sc.Execute()
                    
                    if result != 0:
                        logger.warning(f"Error ejecutando cortocircuito en {line_name}, posición {position}")
                        continue
                    
                    # Obtener datos del escenario del template
                    scenario_template = line_data['scenarios'][position_str]
                    main_relay = scenario_template['main']['relay']
                    
                    # Obtener corrientes de cortocircuito
                    Ikss_bus1 = line.GetAttribute("m:Ikss:bus1")
                    Ikss_bus2 = line.GetAttribute("m:Ikss:bus2")
                    
                    # Estructura para el escenario actual
                    scenario_data = {
                        "main": {
                            "relay": main_relay,
                            "currents": {
                                "bus1": round(Ikss_bus1, 2) if Ikss_bus1 is not None else 0.0,
                                "bus2": round(Ikss_bus2, 2) if Ikss_bus2 is not None else 0.0
                            }
                        },
                        "backups": []
                    }
                    
                    # Procesar líneas de respaldo
                    if 'backups' in scenario_template:
                        for backup in scenario_template['backups']:
                            backup_line_name = backup['line']
                            backup_relay = backup['relay']
                            
                            # Buscar línea de respaldo
                            backup_lines = self.app.GetCalcRelevantObjects(f"{backup_line_name}.ElmLne")
                            if not backup_lines or len(backup_lines) == 0:
                                logger.warning(f"No se encontró la línea de respaldo {backup_line_name}")
                                continue
                            
                            backup_line = backup_lines[0]
                            
                            # Obtener corrientes en la línea de respaldo
                            Ikss_backup_1 = backup_line.GetAttribute("m:Ikss:bus1")
                            Ikss_backup_2 = backup_line.GetAttribute("m:Ikss:bus2")
                            
                            # Agregar datos de respaldo
                            backup_data = {
                                "line": backup_line_name,
                                "relay": backup_relay,
                                "currents": {
                                    "bus1": round(Ikss_backup_1, 2) if Ikss_backup_1 is not None else 0.0,
                                    "bus2": round(Ikss_backup_2, 2) if Ikss_backup_2 is not None else 0.0
                                }
                            }
                            
                            scenario_data["backups"].append(backup_data)
                    
                    # Guardar datos del escenario
                    results_dict[line_name]["scenarios"][position_str] = scenario_data
            
            logger.info(f"Análisis de cortocircuito completado para {len(results_dict)} líneas")
            
            # Guardar resultados en archivo JSON si se proporciona nombre de escenario
            if scenario_name:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"results/short_circuit_{scenario_name}_{timestamp}.json"
                
                with open(filename, 'w') as f:
                    json.dump(results_dict, f, indent=4)
                
                logger.info(f"Resultados de cortocircuito guardados en: {filename}")
                self.app.PrintInfo(f"Resultados guardados en: {filename}")
            
            return results_dict
            
        except Exception as e:
            logger.error(f"Error en análisis de cortocircuito: {e}", exc_info=True)
            self.app.PrintError(f"Error en análisis de cortocircuito: {str(e)}")
            raise