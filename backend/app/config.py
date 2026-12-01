import os
from dotenv import load_dotenv

load_dotenv()

# The weather provider api which is configured in the porgram to openmeteo
weather_api = os.getenv("weather_api")
# The shelly ids fo the existing devices, this shellyplus2pm-xxxxxxxx, your models prefix may be different
BTERASZ = os.getenv("bterasz")
BASZTAL = os.getenv("basztal")
# The MQTT brokers ip for
broker = os.getenv("broker")
#The port where the web app will be alive
port = int(os.getenv("port"))
#The give MQTT clinet_id fro your broker, you have to give this name in shelly app
client_id = os.getenv("client_id")
#Tis is the hashed password which you can sign in with to be in admin mode
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH")
# The home location
lat = int(os.getenv("latitude"))
lon = in(os.getenv("longtitude"))
