# Monthly logbook

One page per month saying how the NAS has been. Good for spotting slow
changes, or for handing the NAS over to someone else.

## Quick reference: How To

| I want to… | Do this |
| --- | --- |
| Open it | Mission Control, then **Logbook** at the bottom of the page |
| See an older month | Pick it from the month menu |
| Print it or save a PDF | **Print** |
| See the numbers behind the chart | Open **Day by day** |
| Turn it off | Remove the Monthly Logbook module |

## What the numbers mean

- **Time watched** is how long TruePanel was running and getting readings. It
  isn't the NAS's uptime: if TruePanel was stopped, that time counts as not
  watched. It is counted from the first day on record.
- **Storage** is the fullest pool, the one TruePanel records every minute.
- **Alerts** come from the Flight Recorder, grouped so a repeating alert is
  one line.
- A gap in the chart means there were no readings that day.

The logbook starts with whatever readings TruePanel still has (up to 30 days)
and can't fill in anything earlier.

## For maintainers

Mission Control rolls the readings up into one record per day, every six hours
and whenever the page is opened. Records are kept for three years in
`/var/lib/truepanel/logbook/days.json`. When the raw readings for a day have
been partly deleted, the fuller record is kept. An unreadable file is renamed
to `days.damaged.json`, never overwritten.
