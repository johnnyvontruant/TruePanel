# Phone alerts

TruePanel can message your phone when something goes wrong: what it is, what
it affects and the first thing to do. It uses [ntfy](https://ntfy.sh), which
is free and needs no account.

## Quick reference: How To

| I want to… | Do this |
| --- | --- |
| Set it up | Mission Control, **Modules**, **Set up Phone Alerts** (or open `/alerts`) |
| Check it works | **Send a test** on that page |
| Stop messages at night | Turn on **Quiet hours** |
| Only hear about emergencies | Set **Which faults** to Critical faults only |
| Open TruePanel by tapping an alert | More options, then enter your dashboard or Tailscale address |
| Turn it off | Untick **Send alerts to my phone**, or remove the module |

Changes apply as soon as you save. Saving needs
`TRUEPANEL_MC_ALLOW_CONFIG_WRITES=true`, like every other setting. Otherwise,
edit the `phone_alerts:` section of `truepanel.yaml` and restart.

## When you get a message

- A fault must show up in two checks in a row, a minute apart.
- You get one message per fault, and another if it becomes critical.
- A failed drive and the pool it weakens count as one fault.
- You're told it's fixed only once the readings are back and clean. Losing
  the readings doesn't count.
- Quiet hours hold ordinary faults. Critical ones always come through.
- If the NAS is offline, the message waits and is tried again.

TruePanel can't message you if the NAS is off or has no internet connection.

## Privacy

Messages pass through the ntfy server, so they never include serial numbers,
addresses or file names. A topic works like a password, so TruePanel suggests
a random one. If you run a private ntfy server, its access token is stored in
`truepanel.yaml` and is never shown in the browser.

## For maintainers

`truepanel/alerts/`: `messages.py` holds the wording, `engine.py` decides what
to send, `ntfy.py` sends it, and `service.py` checks once a minute inside
Mission Control. What has been sent is kept in
`/var/lib/truepanel/alerts/state.json`, so a restart doesn't repeat messages.
