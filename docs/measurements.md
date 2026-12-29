# Measurements and limits

[← Back to the README](../README.md) · **English** · [Français](mesures.md)

Everything that was measured, how, and what the tool cannot do.

## Limits

- **Proposed shelves: check them.** A shelf can be missed, or added by mistake. On the video of a real shop, 6 units out of 6 are indeed shelves or displays, but several floor zones spill over the checkout or the entrance. The app does not recognise the checkout, the entrance or the staff area: the user has to mark them. Between two shelves that are close together, the floor is split down the middle, so a shopper can be counted at the shelf next door.
- **Reaching arms: a minimum.** A hand hidden by the body or by another shopper is missed. A gesture towards a low shelf is only seen if the shopper bends down: from the side, by at least 30°, with the hand at hip height or lower; facing the camera, enough for the hand to go clearly below the hips. Someone who lowers an arm while standing straight, or crouches with a straight back, is missed. Two gestures less than one second apart count as one. A gesture shorter than half a second is missed too. A gesture does not say whether a product was taken, or which one. It is therefore left out of both the funnel and the recommendations.
- **VideoMAE: not reliable here.** It learned from close-ups of hands. On the clip tested, it missed every visible gesture. It needs fine-tuning on shop footage.
- **Busy shop: the count is still a little too high.** 42 paths instead of 32 on the control part of the computer-generated video, and stop rates that are too low (see [the measurement](#measurement-on-a-computer-generated-supermarket)). Do not present these totals as an exact number of shoppers.
- **Paths, not unique shoppers:** someone who is lost and found again is joined back together if their clothes, position and time gap (30 s at most) agree. The longer the absence, the closer the match must be. Two people dressed the same way, for example in uniform, can be confused, and an absence of more than 30 s counts twice.
- **Staff:** only position counts. An employee who walks the aisles is still counted as a shopper, and a shopper who mostly stands in the staff zone is left out.
- **Conversion:** a trip to the checkout is not a purchase. Only till data can confirm one.
- **Shelf profiles:** each shelf is compared with the median of the same shop (visits, stop rate), not with an industry standard. This takes at least 10 paths and 3 shelves, and a gap of at least 20% that exceeds the 90% margin of error. None of the four real clips has enough shoppers. On the control part of the computer-generated video, 3 profiles out of 4 are right at 960 (1 out of 4 at 640).
- **Recommendations:** they compare the shelves with each other and do not prove any cause.

## Processing time

**Measured processing time:** 189 s for a 65 s clip with the search for reaching arms (Ryzen 7 7730U, no graphics card), against 165 s at 640 just before. These times vary a lot on the same laptop: the same clip at 640 had already taken 98 and 121 s. The time grows with the number of shoppers.

## Test of the shelf proposals

Four clips, with the main shelves noted by eye before the computation (confidence threshold: 0.5).

| | Tableware | Oils | Books | Drinks |
|---|---|---|---|---|
| Noted shelves that were found | 5 of 5 | 2 of 2 | 1 of 1 | 1 of 1 |
| Zones proposed | 5 | 4 | 1 | 2 |
| Positions in the hand-drawn zones that are also covered | 99% | 99% | 100% | 98% |

- The two extra zones for the oils are real displays that were not noted at first. The one for the drinks is a blurred unit in the background.
- The last row says that the shopper is in a zone, **not in the right one**. For the tableware, the central table had no zone of its own: most positions in the left aisle now go to that table. Nothing says which of the two splits is right.
- The size of the zones was tuned on these four clips: the coverage elsewhere is still to be measured.

## Measurement on a computer-generated supermarket

An NVIDIA video: a fixed camera placed high up, 22 to 23 characters, exact positions provided. The tracking was tuned on minutes 0 to 3, then measured only once on minutes 7 to 10. The true figures go through the same calculations as those of the app, with the same zones. An absence of more than 30 s counts as a new path, everywhere.

**Control part (minutes 7 to 10).** “Before”: ByteTrack alone, with paths joined only across gaps of up to 10 s.

| | Truth | Before (640) | Now (640) | Before (960) | Now (960) |
|---|---|---|---|---|---|
| Paths | 32 | 89 | **39** | 82 | **42** |
| Stop at a shelf | 81% | 31% | **56%** | 43% | **57%** |
| Identity accuracy (IDF1) | 100% | 36% | **54%** | 37% | **63%** |
| Paths that mix several people | 0 | 17 | **7** | 20 | **9** |
| Matching shelf profiles | – | 1 of 4 | 1 of 4 | 1 of 4 | **3 of 4** |

On the tuning part: 39 (640) and 40 (960) paths for 34 real ones, instead of 86 and 88.

**Second control (minutes 10 to 13), and a trial of a larger detector.** YOLO11s, with nothing tuned, compared with YOLO11n, the one the app uses. The rule was set before seeing the results: adopt it only if it improves both identity **and** the stop rate on both parts, at a similar speed.

| | YOLO11n 640 | YOLO11n 960 | YOLO11s 640 | YOLO11s 960 |
|---|---|---|---|---|
| Detection, per frame | 65 ms | 105 ms | 128 ms | 239 ms |
| Paths, minutes 7 to 10 (real: 32) | 39 | 42 | 41 | 47 |
| Paths, minutes 10 to 13 (real: 29) | 29 | 30 | 32 | 33 |
| Identity accuracy (IDF1), both parts | 54% and 65% | 63% and 69% | 60% and 66% | 65% and 71% |
| Stop at a shelf (real: 81% and 90%) | 56% and 76% | 57% and 87% | 61% and 84% | 51% and 88% |
| Matching shelf profiles, out of 4 | 1 and 2 | 3 and 2 | 3 and 2 | 3 and 2 |

YOLO11s was not adopted: at 640, it is slower than YOLO11n at 960 and confuses people more; at 960, it finds more distant people, but the gain in identity is small, the stop rate drops on one part and detection is twice as slow. Before the new tracking, minutes 10 to 13 gave 63 (640) and 55 (960) paths.

- **Why it was wrong:** ByteTrack only looks at position. Two people crossing each other swapped numbers, and someone hidden for more than 10 s was counted again.
- **A total that is close does not mean everything is right.** Opposite errors cancel out: a single path is still cut into two to four pieces on average, and a few paths mix several people. Stop rates are still too low.
- **960 is the default resolution.** Identity and stop rate are better than at 640 on both parts (by only one point for the stop rate of the first), for a detection that takes about 60% longer. The total number of paths is not better, though: 42 instead of 39 (real: 32), and 30 instead of 29 (real: 29). 640 is still available for a quick trial.
- **Small or partly hidden people:** they are still often missed. The new tracking does not change the detection.
- **Proposed shelves:** 4 of the 6 displays noted by eye before the computation, and no checkout mistaken for a shelf. The zones are too deep for this high camera and spill over the checkouts.
- Tuning and measurement come from the same camera and the same characters, who walk around without really shopping. The test measures tracking, not behaviour or gestures, and a computer-generated picture is not a real camera.

## Test on a real video

A 65 s clip, fixed camera, six shoppers identified by eye.

The app counts 6 shoppers. The first version of path joining had been tuned on this same clip: this result shows that the method works here, not how accurate it is elsewhere.

**Reaching arms.** Gestures noted by eye, second by second, doubtful moments left out. The rule was tuned on the first 33 seconds, then measured only once on the rest:

| | Tuning (7 to 33 s) | Measurement (34 to 65 s) |
|---|---|---|
| Seconds of gesture found | 14 of 16 | 12 of 25 |
| False alarms | 0 of 41 | 0 of 96 |

On the measured part, 4 separate gestures out of 6 are found. The two that are missed come from the same shopper, whose arm is mostly hidden.

**Reaching arms, side view.** Same rule, with no tuning (before bending shoppers were added), on two new clips of one person in the foreground. Gestures noted by eye every half second before the computation, doubtful moments left out:

| | Drinks (23 s) | Books (24 s) |
|---|---|---|
| Moments of gesture found | 24 of 24 | 0 of 6 |
| False alarms | 5 of 18 | 0 of 31 |

- **Drinks:** arms reaching up and to the side, all found. The false alarms are a single 2 s moment when the hand stays in the air between two gestures; the app therefore counts one gesture instead of two.
- **Books:** one very short gesture and two gestures towards the bottom shelf, all missed. Reading a book held in front of the body triggers nothing.
- **Counting:** 1 person out of 1 for the books. 2 out of 2 for the drinks (3 before the new tracking: a blurred shape in the background was taken for a shopper). For the oils, 2 out of 3: the third person, blurred, in the background, is only followed for 0.96 s at the end, just under the 1 s minimum.

**Bending shoppers, added afterwards.** The rule was tuned on these same three clips: this is not a measurement of its accuracy. It finds one of the two gestures towards the bottom shelf (books: 1 moment out of 6 instead of 0); in the other, the person stays upright. No extra false alarm and no other result changed on the three clips.

Measurement on a new clip (oils, 18 s), with nothing tuned, gestures noted by eye before the computation:

| | Oils (18 s) |
|---|---|
| Gestures found | 1 of 2 |
| Moments of gesture found | 2 of 7 |
| False alarms | 0 of 26 |

The first gesture, bending sideways, is found. The second, bending towards the camera, is missed: in the picture, the upper body hardly leans at all. Walking with a can in each hand triggers nothing.

**Shoppers bending towards the camera, added after this measurement.** Seen from the front, the upper body looks shorter and the hand goes far below the hips. With this signal, the clip rises to 6 moments out of 7, still with no false alarm, and the three other clips do not change. The two gestures are too close together and are counted as one. This signal was tuned on this clip: its accuracy is still to be measured on another one.

The side view therefore helps mostly for high and middle shelves. Four clips and few people: these figures are not a general accuracy.

Videos:

- `store-aisle-detection.mp4`, [Intel IoT DevKit sample-videos](https://github.com/intel-iot-devkit/sample-videos), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. Place it in `data/samples`.
- [Looking at books](https://www.pexels.com/video/looking-at-books-17833067/), Konsta Nurkkala, [Woman in Liquor Section of a Shopping Mall](https://www.pexels.com/video/woman-in-liquor-section-of-a-shopping-mall-5100067/), Gustavo Fring, and [A Man Getting Cooking Oil in a Hypermarket Shop](https://www.pexels.com/video/a-man-getting-cooking-oil-in-a-hypermarket-shop-8551735/), TP Motion, [Pexels license](https://www.pexels.com/license/).
- `nvidia-scene071-cam0645/`, [PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces), NVIDIA, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license: `MTMC_Tracking_2024/test/scene_071`, camera 0645 and `ground_truth.txt`.

The annotated versions add zones, boxes and blurring.
