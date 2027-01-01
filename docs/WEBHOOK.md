# Webhook

Locus Vision can tell another program when a zone has too many objects or a camera is offline, for example Home Assistant, Node-RED, n8n or Slack.

1. Edit the zones of a camera, select an area and fill in **Alert when there are more than**. With 0 you get an alert as soon as something is inside.
2. Put the address of the other program in **Settings > Admin > Webhook** and send a test.

When more objects are inside for 5 seconds, the address gets a `POST` with this JSON. A second message with `"over": false` comes when the zone is back within the limit for 5 seconds.

```json
{
	"camera_id": "3f2a…",
	"camera": "Entrance",
	"zone_id": "b71c…",
	"zone": "Queue",
	"count": 6,
	"limit": 5,
	"over": true,
	"text": "Entrance: Queue has 6, more than 5",
	"time": "2026-12-30T13:30:00+00:00"
}
```

When a camera gives no picture for a minute, the address gets this. A second message with `"offline": false` comes when it is back.

```json
{
	"camera_id": "3f2a…",
	"camera": "Entrance",
	"offline": true,
	"text": "Entrance: Offline. The camera does not answer. Check its power, its network and its address.",
	"time": "2026-12-30T13:30:00+00:00"
}
```

The message never has a picture. If the address does not answer, the app tries two more times within a minute.

## How exact is it?

Not perfectly, so do not set a limit that has to be right to the person. On our test videos, with one to three people in a zone, the number was right or off by one in 93 to 100% of the pictures. In a busy street with 20 to 40 people in view the app sees only about half of them, so choose a lower limit there and try it. Do not use it for dense crowds: with about 50 people close together it sees one in five, with more than 100 fewer than one in ten.
