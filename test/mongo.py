from pymongo import MongoClient
# Usa la cadena de conexión obtenida de MongoDB Atlas
client = MongoClient("mongodb+srv://garteagae:bRJ4MYxn0yegDmaY@tg.zyg0h.mongodb.net/?retryWrites=true&w=majority&appName=TG")
# Selecciona la base de datos y colección
db = client["AdaptiveProtection"]
coleccion = db["mi_coleccion"]
# Inserta un documento
coleccion.insert_one({"nombre": "API Windows", "proyecto": "API de protecciones"})
# Consulta los datos
for doc in coleccion.find():
    print(doc)