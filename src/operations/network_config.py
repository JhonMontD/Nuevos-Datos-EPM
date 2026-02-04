"""
Funciones específicas para configuración de red.
"""

def set_element_state(app, bus_id, switch_id, state):
    """
    Configura el estado de un elemento de la red.
    
    Args:
        app: Objeto de aplicación PowerFactory
        bus_id: ID de la barra
        switch_id: ID del interruptor
        state: True para conectado, False para desconectado
        
    Returns:
        bool: True si la configuración fue exitosa, False en caso contrario
    """
    try:
        # Obtener objeto de barra
        bus_objects = app.GetCalcRelevantObjects(f"*{bus_id}.*")
        if not bus_objects:
            return False
        
        bus = bus_objects[0]
        
        # Obtener objeto de interruptor
        switch_objects = bus.GetContents(f"*{switch_id}.*")
        if not switch_objects:
            return False
        
        switch = switch_objects[0]
        
        # Configurar estado (outserv = True significa DESCONECTADO)
        switch.outserv = not state
        
        return True
    except Exception:
        return False

def get_element_state(app, bus_id, switch_id):
    """
    Obtiene el estado actual de un elemento de la red.
    
    Args:
        app: Objeto de aplicación PowerFactory
        bus_id: ID de la barra
        switch_id: ID del interruptor
        
    Returns:
        bool: True si está conectado, False si está desconectado, None si hay error
    """
    try:
        # Obtener objeto de barra
        bus_objects = app.GetCalcRelevantObjects(f"*{bus_id}.*")
        if not bus_objects:
            return None
        
        bus = bus_objects[0]
        
        # Obtener objeto de interruptor
        switch_objects = bus.GetContents(f"*{switch_id}.*")
        if not switch_objects:
            return None
        
        switch = switch_objects[0]
        
        # Obtener estado (outserv = True significa DESCONECTADO)
        return not switch.outserv
    except Exception:
        return None