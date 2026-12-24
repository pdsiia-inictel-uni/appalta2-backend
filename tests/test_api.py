"""Envía una medición firmada a la API (script manual: ESCRIBE en la base de datos de esa API).

  $env:STATION_SECRET_KEY="..."; python -m tests.test_api
"""

import hashlib
import hmac
import os
import time
from decimal import Decimal

import requests


station_code = os.environ.get("STATION_CODE", "EST001-PALTAS")
api_url = os.environ.get("API_URL", "http://127.0.0.1:8000/api")

secret_key = os.environ.get("STATION_SECRET_KEY", "")


def normalize(value):
    if value is None:
        return "NA"

    text = format(Decimal(str(value)), "f")

    if "." in text:
        text = text.rstrip("0").rstrip(".")

    return text


def build_message(
    station_code: str,
    payload: dict
) -> str:

    parts = [

        station_code,

        str(payload["timestamp"]),


        normalize(payload.get("battery_level"))

    ]

    for measurement in payload["measurements"]:

        parts.append(
            measurement["sensor_code"]
        )

        parts.append(
            str(measurement["value"])
        )

    return "|".join(parts)


def main():
    payload = {

        "timestamp": int(time.time()),

        "latitude": -12.123456,

        "longitude": -77.123456,

        "battery_level": 80.3,
        "measurements": [

            {
                "sensor_code": "ambient_temperature",
                "value": 20.0
            },

            {
                "sensor_code": "ambient_humidity",
                "value": 81.5
            },

            {
                "sensor_code": "atmospheric_pressure",
                "value": 1011.5
            },

            {
                "sensor_code": "soil_temperature",
                "value": 24.1
            },

            {
                "sensor_code": "soil_moisture",
                "value": 36.4
            },

            {
                "sensor_code": "soil_ph",
                "value": 6.5
            }

        ],

        "events": [

            {
                "event_type": "Alerta",
                "message": "temperatura",
                "event_code": "201"
            }

        ]

    }


    message = build_message(
        station_code,
        payload
    )

    print("MESSAGE:")
    print(message)


    signature = hmac.new(

        secret_key.encode(),

        message.encode(),

        hashlib.sha256

    ).hexdigest()

    print("SIGNATURE:")
    print(signature)


    headers = {

        "Signature": signature

    }


    response = requests.post(

        f"{api_url}/v1/stations/{station_code}/measurements",

        json=payload,

        headers=headers

    )


    print("STATUS:", response.status_code)

    print("BODY:")
    print(response.text)


if __name__ == "__main__":
    main()
