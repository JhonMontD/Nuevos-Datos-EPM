"""
Funciones específicas para operaciones de flujo de carga.
"""

def execute_load_flow(app):
    """
    Ejecuta el cálculo de flujo de carga en PowerFactory.
    
    Args:
        app: Objeto de aplicación PowerFactory
        
    Returns:
        bool: True si la ejecución fue exitosa, False en caso contrario
    """
    # Obtener objeto de cálculo de flujo de carga
    ldf = app.GetFromStudyCase("ComLdf")
    if not ldf:
        return False
    
    # Configurar opciones de cálculo
    ldf.iopt_net = 0  # Red balanceada
    
    # Ejecutar flujo de carga
    result = ldf.Execute()
    return result == 0

def get_line_results(app):
    """
    Obtiene los resultados de flujo de carga para todas las líneas.
    
    Args:
        app: Objeto de aplicación PowerFactory
        
    Returns:
        list: Lista de diccionarios con los resultados de cada línea
    """
    # Obtener todas las líneas
    lines = app.GetCalcRelevantObjects("*.ElmLne")
    if not lines:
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
    
    return results

def get_bus_results(app):
    """
    Obtiene los resultados de flujo de carga para todas las barras.
    
    Args:
        app: Objeto de aplicación PowerFactory
        
    Returns:
        list: Lista de diccionarios con los resultados de cada barra
    """
    # Obtener todas las barras
    buses = app.GetCalcRelevantObjects("*.ElmTerm")
    if not buses:
        return []
    
    # Recopilar resultados
    results = []
    for bus in buses:
        name = bus.loc_name
        voltage = bus.GetAttribute("m:u")
        voltage_pu = bus.GetAttribute("m:u:pu")
        
        results.append({
            "name": name,
            "voltage_kv": voltage,
            "voltage_pu": voltage_pu
        })
    
    return results