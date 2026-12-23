"""Writes weather.json for the Qalb Mutmain widget.

open-meteo is the base (temperature, apparent temperature, WMO code, humidity, visibility,
wind, day/night) and wttr.in is the check that catches what open-meteo's model misses:
a dust storm reads as "mainly clear" there, because it has no visibility of its own.
wttr carries the explicit Sandstorm/Dust code and a real visibility, so the two together
can tell a dusty sky from a clean one.
"""
import json
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

LAT, LON = 27.1809, 31.1837          # Assiut
TZ = timezone(timedelta(hours=2))    # Africa/Cairo, no DST since 2023
OUT = sys.argv[1] if len(sys.argv) > 1 else 'weather.json'

OM = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s'
      '&current=temperature_2m,apparent_temperature,weather_code,relative_humidity_2m,'
      'visibility,wind_speed_10m,is_day&timezone=Africa%%2FCairo' % (LAT, LON))
WT = 'https://wttr.in/Assiut?format=j1'


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'QalbMutmain/1.0 (+https://qalb.qalb-adhkar)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


RAIN = list(range(51, 58)) + list(range(61, 68)) + list(range(80, 83))
SNOW = list(range(71, 78)) + [85, 86]
STORM = list(range(95, 100))


def classify(code, hum, vis_m, wind_kmh, wt_code, wt_desc, wt_vis_km):
    """One condition, with the dust check first: it is the case that used to fall through."""
    desc = (wt_desc or '').lower()
    dusty_word = wt_code in (137, 143) or 'sandstorm' in desc or 'dust' in desc
    wt_vis_m = (wt_vis_km or 99) * 1000.0
    low_vis = min(vis_m or 99999, wt_vis_m) < 5000
    dry = hum is not None and hum < 40
    if dusty_word or (low_vis and dry):
        return 'dust', 'أتربة وعوالق'
    if code in (45, 48) or (wt_vis_km is not None and wt_vis_km <= 1):
        return 'fog', 'ضباب'
    if code in STORM:
        return 'storm', 'عاصفة رعدية'
    if code in RAIN:
        return 'rain', 'مطر'
    if code in SNOW:
        return 'snow', 'ثلج'
    if wind_kmh is not None and wind_kmh >= 30 and code in (0, 1):
        return 'wind', 'رياح'
    if code == 3:
        return 'overcast', 'غائم'
    if code == 2:
        return 'partly', 'غائم جزئي'
    if code in (0, 1):
        return 'clear', 'صافي'
    return 'unknown', ''


def main():
    out = {'ok': False}
    try:
        om = get(OM)['current']
    except Exception as e:
        om = None
        out['open_meteo_error'] = str(e)[:200]
    wt = None
    try:
        wt = get(WT)['current_condition'][0]
    except Exception as e:
        out['wttr_error'] = str(e)[:200]

    if om is None and wt is None:
        print('both sources failed')
        return 1

    if om is not None:
        temp = om.get('temperature_2m')
        feels = om.get('apparent_temperature')
        code = om.get('weather_code')
        hum = om.get('relative_humidity_2m')
        vis = om.get('visibility')
        wind = om.get('wind_speed_10m')
        is_day = om.get('is_day')
        src = 'open-meteo'
    else:
        temp = float(wt['temp_C'])
        feels = float(wt['FeelsLikeC'])
        code = None
        hum = float(wt['humidity'])
        vis = float(wt['visibility']) * 1000.0
        wind = float(wt['windspeedKmph'])
        is_day = 1
        src = 'wttr'

    wt_code = int(wt['weatherCode']) if wt else None
    wt_desc = wt['weatherDesc'][0]['value'] if wt else ''
    wt_vis = float(wt['visibility']) if wt else None
    if wt is not None:
        src = 'open-meteo+wttr' if om is not None else 'wttr'

    icon, ar = classify(code, hum, vis, wind, wt_code, wt_desc, wt_vis)

    out.update({
        'ok': True,
        'temp': round(float(temp), 1) if temp is not None else None,
        'feels_like': round(float(feels), 1) if feels is not None else None,
        'condition_code': code,
        'condition_ar': ar,
        'icon': icon,
        'humidity': hum,
        'visibility': vis,
        'wind': wind,
        'is_day': is_day,
        'updated_at': datetime.now(TZ).replace(microsecond=0).isoformat(),
        'source': src,
    })
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(json.dumps(out, ensure_ascii=False))
    return 0


sys.exit(main())
