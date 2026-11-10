import os
import json
import time
from typing import List, Dict, Any, Optional
import wideq

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "lg_config.json")

class LGManager:
    def __init__(self, country: str = "FR", language: str = "fr-FR"):
        self.country = country
        self.language = language
        self.client: Optional[wideq.Client] = None
        self._load_client()

    def _load_client(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "client_state" in data:
                        self.client = wideq.Client.load(data["client_state"])
            except Exception as e:
                print(f"[!] Error loading lg_config.json: {e}")
                self.client = None

    def save_client(self):
        if not self.client:
            return
        data = {
            "country": self.country,
            "language": self.language,
            "updated_at": int(time.time()),
            "client_state": self.client.dump()
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_login_url(self) -> str:
        """Returns the official LG ThinQ OAuth URL for French accounts."""
        try:
            gw = wideq.Gateway.discover(self.country, self.language)
            return gw.oauth_url()
        except Exception:
            return (
                f"https://fr.m.lgaccount.com/login/sign_in?"
                f"country={self.country}&language={self.language}&"
                f"svcCode=SVC202&authSvr=oauth2&client_id=LGAO221A02&division=ha&grant_type=password"
            )

    def authenticate_with_callback_url(self, callback_url: str) -> bool:
        """
        Parses redirect callback URL containing access_token and refresh_token,
        then initializes the authenticated client.
        """
        try:
            gw = wideq.Gateway.discover(self.country, self.language)
            auth = wideq.Auth.from_url(gw, callback_url)
            session, devices = auth.start_session()
            self.client = wideq.Client(
                gateway=gw,
                auth=auth,
                session=session,
                country=self.country,
                language=self.language
            )
            self.save_client()
            return True
        except Exception as e:
            print(f"[!] Auth error from URL: {e}")
            raise e

    def authenticate_with_tokens(self, access_token: str, refresh_token: str) -> bool:
        try:
            gw = wideq.Gateway.discover(self.country, self.language)
            auth = wideq.Auth(gw, access_token, refresh_token)
            session, devices = auth.start_session()
            self.client = wideq.Client(
                gateway=gw,
                auth=auth,
                session=session,
                country=self.country,
                language=self.language
            )
            self.save_client()
            return True
        except Exception as e:
            print(f"[!] Auth error from tokens: {e}")
            raise e

    def is_authenticated(self) -> bool:
        return self.client is not None and getattr(self.client, "_auth", None) is not None

    def logout(self):
        self.client = None
        if os.path.exists(CONFIG_FILE):
            try:
                os.remove(CONFIG_FILE)
            except Exception:
                pass

    def get_devices(self) -> List[Dict[str, Any]]:
        """Fetch all connected LG AC devices."""
        if not self.is_authenticated():
            return []

        devices_list = []
        try:
            # Refresh session if needed
            for dev_info in self.client.devices:
                # Filter for AC or Air devices
                if dev_info.type not in (wideq.DeviceType.AC, wideq.DeviceType.AIR_PURIFIER, wideq.DeviceType.DEHUMIDIFIER):
                    continue

                ac = wideq.ACDevice(self.client, dev_info)
                
                # Fetch live status
                status_dict = {
                    "id": dev_info.id,
                    "name": dev_info.name or f"LG AC {dev_info.id[:6]}",
                    "model": dev_info.model_id,
                    "mac": dev_info.mac_address or "LG-WLAN",
                    "online": True,
                    "is_on": False,
                    "current_temp": 22.0,
                    "target_temp": 21.0,
                    "mode": "COOL",
                    "fan_speed": "AUTO",
                    "jet_mode": False,
                    "power_watts": None
                }

                try:
                    ac.monitor_start()
                    # Poll state
                    for _ in range(3):
                        st = ac.poll()
                        if st:
                            status_dict["is_on"] = st.is_on
                            status_dict["current_temp"] = st.temp_cur_c
                            status_dict["target_temp"] = st.temp_cfg_c
                            status_dict["mode"] = st.mode.name if hasattr(st.mode, "name") else "COOL"
                            status_dict["fan_speed"] = st.fan_speed.name if hasattr(st.fan_speed, "name") else "AUTO"
                            break
                        time.sleep(0.3)
                    ac.monitor_stop()
                except Exception as e:
                    print(f"[-] Status poll warning for {dev_info.id}: {e}")

                try:
                    status_dict["power_watts"] = ac.get_power()
                except Exception:
                    pass

                devices_list.append(status_dict)
        except wideq.NotLoggedInError:
            # Try refreshing token
            print("[*] Session expired, refreshing...")
            self.client.refresh()
            self.save_client()
            return self.get_devices()
        except Exception as e:
            print(f"[!] Error getting devices: {e}")

        return devices_list

    def set_power(self, device_id: str, is_on: bool) -> bool:
        dev_info = self.client.get_device(device_id)
        if not dev_info:
            raise ValueError(f"Appareil {device_id} introuvable")
        ac = wideq.ACDevice(self.client, dev_info)
        ac.set_on(is_on)
        return True

    def set_temperature(self, device_id: str, temp_c: float) -> bool:
        dev_info = self.client.get_device(device_id)
        if not dev_info:
            raise ValueError(f"Appareil {device_id} introuvable")
        ac = wideq.ACDevice(self.client, dev_info)
        ac.set_celsius(int(round(temp_c)))
        return True

    def set_mode(self, device_id: str, mode_name: str) -> bool:
        dev_info = self.client.get_device(device_id)
        if not dev_info:
            raise ValueError(f"Appareil {device_id} introuvable")
        ac = wideq.ACDevice(self.client, dev_info)
        
        mode_mapping = {
            "COOL": wideq.ACMode.COOL,
            "HEAT": wideq.ACMode.HEAT,
            "AUTO": wideq.ACMode.AI,
            "FAN": wideq.ACMode.FAN,
            "DRY": wideq.ACMode.DRY,
        }
        target_mode = mode_mapping.get(mode_name.upper(), wideq.ACMode.COOL)
        ac.set_mode(target_mode)
        return True

    def set_fan_speed(self, device_id: str, speed_name: str) -> bool:
        dev_info = self.client.get_device(device_id)
        if not dev_info:
            raise ValueError(f"Appareil {device_id} introuvable")
        ac = wideq.ACDevice(self.client, dev_info)

        speed_mapping = {
            "AUTO": wideq.ACFanSpeed.AUTO,
            "LOW": wideq.ACFanSpeed.LOW,
            "MID": wideq.ACFanSpeed.MID,
            "HIGH": wideq.ACFanSpeed.HIGH,
        }
        target_speed = speed_mapping.get(speed_name.upper(), wideq.ACFanSpeed.AUTO)
        ac.set_fan_speed(target_speed)
        return True

lg_manager = LGManager()
