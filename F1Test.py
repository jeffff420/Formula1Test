import fastf1
from fastf1 import plotting
import matplotlib.pyplot as plt

# Enable cache (make sure the folder exists)
fastf1.Cache.enable_cache('cache')

# Load session
session = fastf1.get_session(2023, 'Bahrain', 'Q')
session.load()

# Fastest laps
lec = session.laps.pick_driver('LEC').pick_fastest()
ver = session.laps.pick_driver('VER').pick_fastest()

# Use get_telemetry() because it includes Distance
lec_tel = lec.get_telemetry()
ver_tel = ver.get_telemetry()

# Optional: show first few rows
print(lec_tel.head())

# Plot speed vs distance
plt.plot(lec_tel['Distance'], lec_tel['Speed'], label='Leclerc')
plt.plot(ver_tel['Distance'], ver_tel['Speed'], label='Verstappen')

plt.xlabel("Distance (m)")
plt.ylabel("Speed (km/h)")
plt.title("Fastest Lap – Speed Comparison")
plt.legend()
plt.show()