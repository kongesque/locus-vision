# Benchmarks

## Raspberry Pi 5 (8 GB)

Time to look at one whole 1280×720 picture with YOLO26 Small. Measured for 15 seconds with ONNX Runtime 1.32.0 on Raspberry Pi OS (Debian 13).

| Setting                  |  FPS |  Median | 99% of frames |
| ------------------------ | ---: | ------: | ------------: |
| Normal                   | 24.1 | 41.5 ms |       42.0 ms |
| Small or distant objects | 13.7 | 73.1 ms |       74.2 ms |

This is the file for ARM processors. On the 5,000 photos of COCO val2017, run on the Raspberry Pi, it gets 38.7 mAP with the normal setting.

The app uses three of the four cores for detection, so one is left for the cameras and the web app. All four would be 4% faster and use 40% more CPU.

## Cameras

The app looks only at the parts of a picture where something changed, and less often when everything moves slowly. So the work depends on the scene. This is the whole app with 1080p cameras at 15 FPS and the default model, without a viewer. A Pi 5 has 400% of processor time.

The cameras are videos that play in a loop. The busy scenes are real recordings. The quiet and normal scenes are made by us: real people, cut out of a busy recording and put on its empty background, so we know exactly who is there.

| Scene                       | Cameras | Looks per second, all cameras |   Processor |       Memory |
| --------------------------- | ------: | ----------------------------: | ----------: | -----------: |
| Quiet, one person at a time |       1 |                        15 → 7 |  128% → 32% | 220 → 197 MB |
| Quiet                       |       4 |                       30 → 25 | 327% → 168% | 435 → 300 MB |
| Normal, a few people        |       1 |                       15 → 12 | 209% → 107% | 220 → 198 MB |
| Normal                      |       2 |                       21 → 21 | 359% → 221% | 290 → 240 MB |
| Normal                      |       4 |                       17 → 24 | 382% → 340% | 440 → 310 MB |
| Busy, 20 to 40 people       |       1 |                       15 → 12 | 219% → 167% | 218 → 196 MB |
| Busy                        |       2 |                       20 → 17 | 356% → 309% | 291 → 239 MB |
| Busy                        |       4 |                       16 → 17 | 382% → 381% | 438 → 308 MB |

Left is the app before this, which looked at the whole picture as soon as something moved. A viewer adds 15 to 30%. The page shows about 13 pictures per second and does not wait for the model. It is 0.2 seconds late, so that the boxes fit. With four cameras it shows 5 to 8 per second, because the model comes first. A busy place with many people gains the least, because something moves everywhere.

Does it still count the same? We replayed videos with known people at the speed of a Pi 5, three times each. The settings were chosen on other videos. The quiet and normal scenes are made as above, so a real camera can give other results.

| Scenes          |       Line F1 | Zone entry F1 | ID switches |  People found |
| --------------- | ------------: | ------------: | ----------: | ------------: |
| Busy, 2 videos  | 85.0% → 85.1% | 73.1% → 75.5% |     61 → 50 | 41.2% → 45.1% |
| Normal, 4 parts | 83.2% → 83.7% | 68.7% → 76.2% |     22 → 17 | 80.4% → 79.6% |
| Quiet, 5 parts  | 93.5% → 96.9% | 88.0% → 98.6% |      17 → 5 | 87.2% → 81.7% |

F1 counts both missed and false events, and 100% is perfect. "People found" is the share of people with a box at a given moment. It is lower in quiet scenes: a person who is hard to see gets fewer tries.

Four more street videos from MOT15 are harder: the line F1 is 79.6% and the zone entry F1 75.5%.

Dense crowds do not work. In four videos from MOT20, with 46 to 195 small people in each picture, the line F1 is 19.8% and the zone entry F1 35.7%. The app finds 22% to 1% of the people, so its counts are far too low. We ran these videos only once, after all settings were chosen.

Fast cars are hard when many cameras share the processor, because they move far between two looks. We counted cars on nine public traffic cameras in Iowa, 90 seconds each, that were not used to choose the settings. The reference is three models together on every picture. On one more highway we also counted by eye, and it agreed on 103 of 105 cars.

| Looks per second | Line F1 before | Line F1 after |
| ---------------: | -------------: | ------------: |
|                4 |            64% |           87% |
|              7.5 |            88% |           90% |
|               15 |            92% |           92% |

The hardest one has small, dark cars: the app still finds only 56% of them at 4 looks, 66% at 7.5 and 77% at 15. When objects move further than 0.7 times their size between two looks, the live page says that some are not counted.

A camera with a smaller stream needs less: 960×540 in place of 1080p takes 93% of processor time and not 105% in the normal scene. 4K cameras get fewer looks than before, about 4 per second and not 6. Use their smaller second stream.

## Tracking

We replayed the same detections through both trackers at fixed rates and with irregular gaps. A crossing matched when the line and direction agreed and the times were within 0.6 seconds. MOT17-04 and PETS09 were held out while tuning.

| Held-out replay | Line F1 before | Line F1 after | Repeated crossings by nearly still people |
| --------------- | -------------: | ------------: | ----------------------------------------- |
| 25 FPS          |          79.8% |         86.1% | 35 → 7                                    |
| 7.5 FPS         |          80.8% |         85.1% | 27 → 8                                    |
| Irregular gaps  |          82.2% |         84.5% | 17 → 7                                    |

PETS09 was capped at its source rate of 7 FPS. At 7.5 FPS on the held-out clips, ID switches rose from 43 to 50 and matched zone entries fell from 46 to 44.

## Measure it yourself

This tests all installed models. Stop the app first.

```sh
cd backend
.venv/bin/python scripts/benchmark.py
```
