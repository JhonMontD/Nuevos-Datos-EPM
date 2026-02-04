"""
Funciones específicas para operaciones de cortocircuito.
"""

def execute_short_circuit(app, line):
    """
    Ejecuta un análisis de cortocircuito en una línea específica.
    
    Args:
        app: Objeto de aplicación PowerFactory
        line: Objeto de línea o ID de línea
        
    Returns:
        bool: True si la ejecución fue exitosa, False en caso contrario
    """
    # Obtener objeto de cálculo de cortocircuito
    sc = app.GetFromStudyCase("ComShc")
    if not sc:
        return False
    
    # Si se proporciona un ID de línea, obtener el objeto
    if isinstance(line, str):
        lines = app.GetCalcRelevantObjects(f"{line}.ElmLne")
        if not lines:
            return False
        line = lines[0]
    
    # Configurar cortocircuito
    sc.shcobj = line
    sc.iopt_shc = 0  # Cortocircuito trifásico
    
    # Ejecutar cortocircuito
    result = sc.Execute()
    return result == 0

def get_short_circuit_results(app, line):
    """
    Obtiene los resultados de cortocircuito para una línea específica.
    
    Args:
        app: Objeto de aplicación PowerFactory
        line: Objeto de línea o ID de línea
        
    Returns:
        dict: Diccionario con los resultados de cortocircuito
    """
    # Si se proporciona un ID de línea, obtener el objeto
    if isinstance(line, str):
        lines = app.GetCalcRelevantObjects(f"{line}.ElmLne")
        if not lines:
            return {"error": f"Línea {line} no encontrada"}
        line = lines[0]
    
    # Obtener resultados
    try:
        sc_current = line.GetAttribute("m:Ikss")
        v1pu = line.GetAttribute("m:u1pu")
        v2pu = line.GetAttribute("m:u2pu")
        
        return {
            "line": line.loc_name,
            "short_circuit_current_ka": sc_current,
            "voltage_at_bus1_pu": v1pu,
            "voltage_at_bus2_pu": v2pu
        }
    except Exception as e:
        return {
            "line": line.loc_name,
            "error": str(e)
        }