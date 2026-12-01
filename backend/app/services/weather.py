import requests
import json
from datetime import datetime
import time
from app.config import weather_api, lat, lon
import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry


'''
url_home = f"https://api.openweathermap.org/data/4.0/onecall/current?lat=47.4410&lon=19.0322&units=metric&appid={weather_api}"
url_bme =f"https://api.openweathermap.org/data/4.0/onecall/current?lat=47.47320&lon=19.0589&units=metric&appid={weather_api}"

def get_current(where):
	try:
		#print(url_home)
		response = ""
		if where == "home":
			response = requests.get(url_home)
		elif where == "bme":
			response = requests.get(url_bme)
		response.raise_for_status()
		str = " "
		data = response.json()
		#print(time.ctime(data["data"][0]["sunrise"]))
		if data["data"][0].get("rain",0) != 0 and data["data"][0].get("snow",0) != 0:
			str = "rain snow"
		elif  data["data"][0].get("rain",0) != 0 and data["data"][0].get("snow",0) == 0:
			str == "rain"
		elif  data["data"][0].get("rain",0) == 0 and data["data"][0].get("snow",0) != 0:
			str = "snow"
		simplifed_data = {
			"lat": data["lat"],
			"lon": data["lon"],
			"ts": data["timezone"],
			"sunrise": datetime.fromtimestamp(data["data"][0]["sunrise"]),
			"sunset": datetime.fromtimestamp(data["data"][0]["sunset"]),
			"sr_unix":data["data"][0]["sunrise"],
			"ss_unix":data["data"][0]["sunset"],
			"temp": data["data"][0]["temp"],
			"feel_temp": data["data"][0]["feels_like"],
			"humidity": data["data"][0]["humidity"],
			"wind_speed": data["data"][0]["wind_speed"],
			"uv": data["data"][0]["uvi"],
			"conditions": {
				"rain":data["data"][0].get("rain",0),
				"snow":data["data"][0].get("snow",0)
			},
			"group": data["data"][0]["weather"][0]["main"],
			"extra": str,
			"description": data["data"][0]["weather"][0]["description"],
			"icon": data["data"][0]["weather"][0]["icon"],
			"city": "Budapest"
		}
		return simplifed_data
	except requests.exceptions.HTTPError as http_error:
		print(f"HTTP fault happened: {http_error}")
	except Exception as error:
		print(f"Other fault happened: {error}")

def get_forecast():
	try:



	except requests.exceptions.HTTPError as http_error:
		print(f"HTTP fault happened: {http_error}")
	except Exception as error:
		print(f"Other fault happened: {error}")



#print(get_current())
'''

def get_weather():
	# Setup the Open-Meteo API client with cache and retry on error
	cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
	retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
	openmeteo = openmeteo_requests.Client(session = retry_session)

	# Make sure all required weather variables are listed here
	# The order of variables in hourly or daily is important to assign them correctly below
	url = "https://api.open-meteo.com/v1/forecast"
	params = {
		"latitude": lat,
		"longitude": lon,
		"daily": ["sunrise", "sunset", "temperature_2m_max", "temperature_2m_min", "daylight_duration", "sunshine_duration", "rain_sum", "weather_code", "snowfall_sum"],
		"hourly": ["temperature_2m", "rain", "apparent_temperature", "wind_speed_10m", "uv_index", "weather_code", "snowfall"],
		"current": ["temperature_2m", "relative_humidity_2m", "rain", "apparent_temperature", "snowfall", "weather_code"],
		"timezone": "Europe/Berlin",
	}
	responses = openmeteo.weather_api(url, params = params)

	# Process first location. Add a for-loop for multiple locations or weather models
	response = responses[0]
	'''print(f"Coordinates: {response.Latitude()}°N {response.Longitude()}°E")
	print(f"Elevation: {response.Elevation()} m asl")
	print(f"Timezone: {response.Timezone()}{response.TimezoneAbbreviation()}")
	print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")
'''
	# weather code LUT
	wmo= {
	"0": "Tiszta égbolt",
	"1": "Többnyire derült",
	"2": "Részben felhős",
	"3": "Borult",
	"45": "Köd",
	"48": "Zúzmarás köd",
	"51": "Gyenge szitálás",
	"53": "Mérsékelt szitálás",
	"55": "Erős szitálás",
	"56": "Gyenge ónos szitálás",
	"57": "Erős ónos szitálás",
	"61": "Gyenge eső",
	"63": "Mérsékelt eső",
	"65": "Heves eső",
	"66": "Gyenge ónos eső",
	"67": "Erős ónos eső",
	"71": "Gyenge havazás",
	"73": "Mérsékelt havazás",
	"75": "Erős havazás",
	"77": "Hódara",
	"80": "Gyenge zápor",
	"81": "Mérsékelt zápor",
	"82": "Heves zápor",
	"85": "Gyenge hózápor",
	"86": "Erős hózápor",
	"95": "Zivatar",
	"96": "Zivatar enyhe jégesővel",
	"97": "Heves zivatar",
	"99": "Zivatar erős jégesővel"
	}

	# Process current data. The order of variables needs to be the same as requested.
	current = response.Current()
	temp = current.Variables(0).Value()
	humidity = current.Variables(1).Value()
	rain = current.Variables(2).Value()
	feels_like = current.Variables(3).Value()
	snow = current.Variables(4).Value()
	wc = wmo[str(int(current.Variables(5).Value()))]
	
	print(f"\nCurrent time: {current.Time()}")
	print(f"temp: {temp}")
	print(f"humidity: {humidity}")
	print(f"rain: {rain}")
	print(f"feels_like: {feels_like}")
	print(f"snow: {snow}")
	print(f"wc: {wc}")

	# Process hourly data. The order of variables needs to be the same as requested.
	hourly = response.Hourly()
	hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
	hourly_rain = hourly.Variables(1).ValuesAsNumpy()
	hourly_apparent_temperature = hourly.Variables(2).ValuesAsNumpy()
	hourly_wind_speed_10m = hourly.Variables(3).ValuesAsNumpy()
	hourly_uv_index = hourly.Variables(4).ValuesAsNumpy()
	raw_codes = hourly.Variables(5).ValuesAsNumpy()
	hourly_weather_code = [wmo[str(int(code))] for code in raw_codes]
	hourly_snowfall = hourly.Variables(6).ValuesAsNumpy()

	hourly_data = {
		"date": pd.date_range(
			start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
			end =  pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
			freq = pd.Timedelta(seconds = hourly.Interval()),
			inclusive = "left"
		).tz_convert(response.Timezone().decode())
	}

	hourly_data["temperature_2m"] = hourly_temperature_2m
	hourly_data["rain"] = hourly_rain
	hourly_data["apparent_temperature"] = hourly_apparent_temperature
	hourly_data["wind_speed_10m"] = hourly_wind_speed_10m
	hourly_data["uv_index"] = hourly_uv_index
	hourly_data["weather_code"] = hourly_weather_code
	hourly_data["snowfall"] = hourly_snowfall

	hourly_dataframe = pd.DataFrame(data = hourly_data)
	def determine_hourly_extra(row):
	    conditions = []
	    if row["rain"] > 0:
	        conditions.append("rain")
	    if row["snowfall"] > 0:
	        conditions.append("snow")
	    return ", ".join(conditions)

	hourly_dataframe["extra"] = hourly_dataframe.apply(determine_hourly_extra, axis=1)
	print("\nHourly data\n", hourly_dataframe.head(30))
	hourly_dataframe["date"] = hourly_dataframe["date"].astype('int64')
	hourly_dataframe = hourly_dataframe.fillna(0)
	# Process daily data. The order of variables needs to be the same as requested.
	daily = response.Daily()
	daily_sunrise = daily.Variables(0).ValuesInt64AsNumpy()
	daily_sunset = daily.Variables(1).ValuesInt64AsNumpy()
	daily_temperature_2m_max = daily.Variables(2).ValuesAsNumpy()
	daily_temperature_2m_min = daily.Variables(3).ValuesAsNumpy()
	daily_daylight_duration = daily.Variables(4).ValuesAsNumpy()
	daily_sunshine_duration = daily.Variables(5).ValuesAsNumpy()
	daily_rain_sum = daily.Variables(6).ValuesAsNumpy()
	raw_codes = daily.Variables(7).ValuesAsNumpy()
	daily_weather_code = [wmo[str(int(code))] for code in raw_codes]
	daily_snowfall_sum = daily.Variables(8).ValuesAsNumpy()

	daily_data = {
		"date": pd.date_range(
			start = pd.to_datetime(daily.Time(), unit = "s", utc = True),
			end =  pd.to_datetime(daily.TimeEnd(), unit = "s", utc = True),
			freq = pd.Timedelta(seconds = daily.Interval()),
			inclusive = "left"
		).tz_convert(response.Timezone().decode())
	}

	daily_data["sunrise"] = daily_sunrise
	daily_data["sunset"] = daily_sunset
	daily_data["temperature_2m_max"] = daily_temperature_2m_max
	daily_data["temperature_2m_min"] = daily_temperature_2m_min
	daily_data["daylight_duration"] = daily_daylight_duration
	daily_data["sunshine_duration"] = daily_sunshine_duration
	daily_data["rain_sum"] = daily_rain_sum
	daily_data["weather_code"] = daily_weather_code
	daily_data["snowfall_sum"] = daily_snowfall_sum

	daily_dataframe = pd.DataFrame(data = daily_data)
	#It calculates whether there is rain or snow
	def determine_daily_extra(row):
	    conditions = []
	    if row["rain_sum"] > 0:
	        conditions.append("rain")
	    if row["snowfall_sum"] > 0:
	        conditions.append("snow")
	    return ", ".join(conditions)

	# We create the "extra" part
	daily_dataframe["extra"] = daily_dataframe.apply(determine_daily_extra, axis=1)
	print("\nDaily data\n", daily_dataframe)
	daily_dataframe["date"] = daily_dataframe["date"].astype('int64')
	daily_dataframe = daily_dataframe.fillna(0)
	allweather = {
    		"current": {
        		"time": int(current.Time()),
        		"temp": float(temp),
        		"humidity": float(humidity),
       			"rain": float(rain),
        		"feels_like": float(feels_like),
        		"snow": float(snow),
        		"weather_code": wc
    		},
		"forecast" : {
    			"hourly": hourly_dataframe.to_dict(orient="records"),
    			"daily": daily_dataframe.to_dict(orient="records")
		}
	}
	#print(json.dumps(allweather,indent = 4, ensure_ascii=False))
	return allweather
#print(f"{get_forecast()}")
