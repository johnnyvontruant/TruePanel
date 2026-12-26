# Home Assistant link

Shows the NAS's health in Home Assistant, so a fault can turn a light red or
appear on your dashboard. Home Assistant can read TruePanel. It can't control
it.

## Quick reference: How To

| I want to… | Do this |
| --- | --- |
| Set it up | Mission Control, **Modules**, **Set up Home Assistant Link**, then follow the page |
| Find the sensors | Search Home Assistant's entities for **TruePanel** |
| Turn a light red on a fault | Copy the automation from the same page |
| Turn it off | Remove the module, and delete the text from `configuration.yaml` |

## What you get

| Entity | Shows |
| --- | --- |
| `binary_sensor.truepanel_problem` | On when anything needs attention |
| `sensor.truepanel_status` | `ok`, `caution`, `critical` or `unknown` |
| `sensor.truepanel_message` | The fault in one sentence |
| `sensor.truepanel_cpu`, `_memory`, `_hottest_drive`, `_fullest_pool` | Readings |
| `sensor.truepanel_files_waiting_for_usb` | Loadmaster files not yet on a USB drive |

A missing reading shows as unavailable, never as zero. The problem sensor is
also unavailable when TruePanel can't tell, so "off" always means "no problem".

## If nothing shows up

- Open `http://YOUR-NAS:8787/api/v1/home-assistant` from the machine running
  Home Assistant. If it doesn't load there, Home Assistant can't reach it.
- TruePanel must listen on the network: `TRUEPANEL_MC_HOST=0.0.0.0` in
  `/etc/default/truepanel-mission-control`.
- **Home Assistant as a virtual machine on the same NAS:** by default a TrueNAS
  virtual machine can reach everything on your network except the NAS it runs
  on. It needs a network bridge, set up in TrueNAS under Network. Changing
  that can briefly drop the NAS off the network, so do it at home.
- If the whole NAS stops, a Home Assistant that runs on it stops too. Phone
  alerts have the same limit.
