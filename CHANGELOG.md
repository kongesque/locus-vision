# Changelog

## 1.3

Fewer surprises.

- A message when a camera is offline, and when it is back
- A large upload no longer stops the cameras for seconds
- The database stays much smaller
- A way to reset a forgotten password
- How to back up and restore

## 1.2

Smoother live view.

- About 13 pictures per second with one or two cameras on a Raspberry Pi 5, before 7 to 9
- The live picture no longer waits for the model. It is 0.2 seconds late, so the boxes still fit
- With more cameras the model comes first, and the picture is a little smoother than before
- A page in the background no longer costs extra work

## 1.1.1

Safer and more stable.

- Stricter limits for sign-in and for large requests
- Live pages close when a session ends
- The model file is checked after the download
- An upload that does not fit on the disk is refused
- The last admin cannot be deleted
- The container runs with fewer rights

## 1.1

Clear numbers.

- Each zone and line has its own count, with in and out apart
- The live page shows the counts of today, also after a restart. Analytics adds a visit when it ends
- A camera without zones counts the whole picture: today, by hour and how long they stay
- New zones count people, cars, buses and trucks, not everything
- Counts for Prometheus
- A camera that hangs no longer delays a change or a restart

## 1.0

The first version.

- Count people and vehicles in zones and at lines
- See how many are there now, and if today is normal
- Get an alert when a zone is too full
- Light enough for a Raspberry Pi 5
