"""3.0.0-beta2: a capture time that a camera wrote, or one that somebody or a program
gave a roll (film-metadata-injector: midnight plus one second a frame). Two equal ones of
the second kind say nothing of the photo: the next roll of that day has them too."""
from _r130_helpers import (A, FAST, HOSTILE, load, needs_tools, run, tag, write_jpeg, write_png,
                           write_tiff)

ENC = "jxl_tiff_encoder"
com = load("jxl_photo_common")


TIMES = {
    "a camera": (("-ExifIFD:ExposureTime=1/60", "-ExifIFD:FNumber=4"), "10:00:00", None, True),
    "only an aperture": (("-ExifIFD:FNumber=4",), "10:00:00", None, True),
    "only a speed": (("-ExifIFD:ExposureTime=2",), "10:00:00", None, True),
    "a scanner": (("-IFD0:Make=NORITSU", "-ExifIFD:ISO=400"), "10:00:00", None, False),
    "zeros": (("-ExifIFD:ExposureTime=0", "-ExifIFD:FNumber=0"), "10:00:00", None, False),
    "film, copied with a camera": (("-ExifIFD:ExposureTime=1/60",), "00:09:59", None, False),
    "ten past": (("-ExifIFD:ExposureTime=1/60",), "00:10:00", None, True),
    "with a fraction": (("-ExifIFD:ExposureTime=1/60",), "00:00:07", "31", True),
}


@needs_tools
def test_who_wrote_the_time(tmp_path):
    """The same answer from the TIFF, the JXL made of it, a JPEG and a PNG."""
    d = tmp_path / HOSTILE / "a"
    for name, (args, clock, sub, _) in TIMES.items():
        for f in (write_tiff(d / f"{name}.tif", 1), write_png(d / f"{name}.png", 1),
                  write_jpeg(d / f"{name}.jpg", 1)):
            tag(f, *args, f"-ExifIFD:DateTimeOriginal=2024:01:01 {clock}",
                *([f"-ExifIFD:SubSecTimeOriginal={sub}"] if sub else []))
    assert run(tmp_path, ENC, d, "--mode", "8", *FAST)[0] == 0
    for name, (_a, clock, sub, camera) in TIMES.items():
        for ending in ("tif", "jxl", "jpg", "png"):
            m, = com._picture_moments(d / f"{name}.{ending}")
            assert m == ("2024:01:01 " + clock, sub) and m.camera is camera, (name, ending)
        assert com._jxl_says(d / f"{name}.jxl").moment.camera is camera


def test_both_sides_and_every_page():
    def moment(camera):
        m = com._Moment((A, None))
        m.camera = camera
        return m
    yes, no = moment(True), moment(False)
    assert com._by_camera([yes], yes) and com._by_camera([yes, yes], yes)
    for mine, theirs in (([], yes), ([yes], None), ([no], yes), ([yes], no), ([yes, no], yes)):
        assert not com._by_camera(mine, theirs)
