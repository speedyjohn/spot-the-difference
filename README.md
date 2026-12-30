# Spot the Difference

Open a photo and get a "find the differences" puzzle, to play on the screen or to print.

![A painted house twice, and seven differences circled one by one](docs/demo.gif)

The changes are made to look as if they had always been there. Things disappear, appear twice, move, turn around, grow, shrink or get another colour.

- **Differences** and **Difficulty** - from 1 to 10, from obvious to mean
- **Hint** - a circle of light with a difference somewhere in it
- **Show answers** - all of them, and **Swap** for any change you don't like
- **Black and white** - for a printer without colour, nothing depends on colour then
- **Print** and **Save as picture** - one page with the answers upside down at the bottom
- `+` and `-` or two fingers zoom both pictures together

The address of an example puzzle can be shared, it opens the same differences.

## Running it

You need Python 3.12+ and Node 20+.

```bash
cd frontend
npm install
npm run build

cd ../backend
pip install -e .
uvicorn spotdiff.app:app
```

Open http://localhost:8000. For frontend work, run `npm run dev` alongside.

There is also a command line version. It saves the puzzle and the answers next to the photo:

```bash
spot-the-difference photo.jpg --count 7 --seed 3
```

Tests: `pip install -e .[dev] && pytest` in `backend`, `npm test` in `frontend`.

## How it works

1. **Things.** The photo is split into patches of similar colour, from fine to coarse. A compact patch with a clear outline is a thing. So is any hole in a larger patch, however many colours it has: a window is a hole in a wall.
2. **Hiding.** To remove a thing, the program looks around for a place where the surroundings are the same and copies what is there. The difference in light along the edge is spread smoothly over the copy, so no seam is left.
3. **Changing.** Adding, moving, turning and resizing put the thing back somewhere else in the same way. Paint is only for things that have a colour of their own.
4. **Being picky.** Most attempts are thrown away: the background doesn't fit, the seam would show, or the change is too faint to find. Leaves and gravel forgive more than a plain wall.

There is no generative model. Everything in the changed picture comes from the same photo. The server makes up to 16 changes in about four seconds, and the browser picks from them, so the controls answer at once. Nothing is stored.

## Limits

- photos with many separate things work best: streets, shelves, tables. A portrait or an empty beach may give only three or four changes
- it doesn't know what it is looking at, so a change can be strange, like a window in mid-air
- shadows stay when their owner is gone
- faces are left alone if they are found, very small ones may not be. The rest of a person is fair game
- photos up to 4 MB, worked on at up to 1200 pixels

Example photos are from the [Kodak image suite](https://r0k.us/graphics/kodak/), released for unrestricted use. Faces are found with [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) (MIT). The fonts are Zilla Slab, Spectral and Libre Franklin (OFL).
