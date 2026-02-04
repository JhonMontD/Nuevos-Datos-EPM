import asyncio
import websockets
import json
import uuid
import logging
from src.core.message_processor import MessageProcessor

logger = logging.getLogger("powerfactory_client")

class WebSocketClient:
    """Cliente WebSocket que se conecta al servidor y procesa mensajes"""
    
    def __init__(self, config):
        """Inicializar cliente WebSocket"""
        self.config = config
        self.server_url = config['WebSocket']['server_url']
        self.reconnect_delay = int(config['WebSocket']['reconnect_delay'])
        self.client_id = str(uuid.uuid4())[:8]
        self.processor = MessageProcessor(config)
        self.websocket = None
        self.connected = False
    
    async def start(self):
        """Iniciar cliente y mantener conexión"""
        logger.info(f"ID de máquina local: {self.client_id}")
        logger.info(f"IMPORTANTE: Usa este ID para enviar mensajes a esta máquina: {self.client_id}")
        
        # Inicializar PowerFactory
        success = await self.processor.initialize_powerfactory()
        if not success:
            logger.error("No se pudo inicializar PowerFactory. Abortando.")
            return
        
        # Mantener conexión activa
        while True:
            try:
                await self._connect_and_receive()
            except Exception as e:
                logger.error(f"Error de conexión: {e}")
            
            logger.info(f"Intentando reconectar en {self.reconnect_delay} segundos...")
            await asyncio.sleep(self.reconnect_delay)
    
    async def _connect_and_receive(self):
        """Conectar al servidor y recibir mensajes"""
        logger.info(f"Conectando a {self.server_url}...")
        
        async with websockets.connect(self.server_url) as websocket:
            self.websocket = websocket
            self.connected = True
            
            # Registrarse como máquina local
            await websocket.send(json.dumps({
                "type": "register_local",
                "client_id": self.client_id
            }))
            
            logger.info(f"Conectado al servidor como máquina local con ID: {self.client_id}")
            logger.info(f"Esperando mensajes...")
            
            # Bucle de recepción de mensajes
            while True:
                try:
                    message = await websocket.recv()
                    await self._handle_message(message)
                except websockets.ConnectionClosed:
                    logger.warning("Conexión cerrada por el servidor")
                    self.connected = False
                    break
    
    async def _handle_message(self, message):
        """Procesar mensaje recibido"""
        try:
            data = json.loads(message)
            
            # Solo procesar mensajes entrantes
            if data.get('type') == 'incoming_message':
                sender = data.get('sender', 'unknown')
                content = data.get('content', '')
                message_id = data.get('message_id', 'unknown')
                
                logger.info(f"Mensaje recibido de: {sender}")
                
                # Procesar mensaje
                try:
                    # Procesar el mensaje
                    response = await self.processor.process_message(content)
                    
                    # Enviar acuse de recibo
                    await self._send_response(sender, message_id, response)
                    
                except Exception as e:
                    logger.error(f"Error procesando mensaje: {e}", exc_info=True)
                    # Enviar error
                    await self._send_response(sender, message_id, {
                        'status': 'error',
                        'message': str(e)
                    })
        except json.JSONDecodeError:
            logger.error("Mensaje recibido no es JSON válido")
        except Exception as e:
            logger.error(f"Error manejando mensaje: {e}", exc_info=True)
    
    async def _send_response(self, target_id, message_id, response_data):
        """Enviar respuesta al remitente del mensaje"""
        if not self.connected or not self.websocket:
            logger.error("No se puede enviar respuesta: sin conexión")
            return
        
        try:
            # Preparar respuesta
            response = {
                "type": "message_received",
                "sender": self.client_id,
                "target_id": target_id,
                "reply_to": message_id,
                "status": response_data.get('status', 'success'),
                "message": response_data.get('message', 'Procesado correctamente'),
                "data": response_data.get('data', {})
            }
            
            # Enviar respuesta
            await self.websocket.send(json.dumps(response))
            logger.info(f"Respuesta enviada a {target_id}")
            
        except Exception as e:
            logger.error(f"Error enviando respuesta: {e}")