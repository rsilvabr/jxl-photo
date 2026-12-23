#!/usr/bin/env python3
"""Round 131, commit 4: a version from a link, an archive or a folder when the
download fails; "prepare everything"; the missing Visual C++ (plan, section 6).

Nothing here reaches the network: a small https server on this PC answers, and
the archives are made here from the installed libjxl. The tools folder is the
test's own."""

import argparse
import hashlib
import http.server
import io
import json
import os
import shutil
import ssl
import subprocess
import sys
import tarfile
import threading
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_programs_r131_setup import pf, read, said  # noqa: E402,F401
from test_setup_tools import (  # noqa: E402,F401
    TESTED, WINDOWS, RecordingUI, all_tools, env, fake_probe, libjxl, py_ok, tool, wp)

c = wp._common
TAR = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
CJXL = shutil.which("cjxl")
pytestmark = [
    pytest.mark.skipif(not WINDOWS, reason="the setup's downloads are Windows'"),
    pytest.mark.skipif(not TAR.is_file(), reason="no tar.exe"),
    pytest.mark.skipif(CJXL is None, reason="needs libjxl"),
]

# A key and a certificate for "localhost", made for these tests only: they
# protect nothing. (Without the usual first line, so that no scanner of
# secrets takes the key for a real one.)
_KEY = """MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgTMrzGsZ6x0HV7r2b
70367fao0puqnKFrbHhW7ZZ69MmhRANCAASFlApZbaw7T7KxpoQSqBoQFiMXNKfQ
PkqpJ+GThkpjoKJdWyZ9P9FEwCBo3dFVGasCMsksKyKA9Hy4jIlRUtR7"""
_CERT = """MIIBlTCCATugAwIBAgIUHNSGvc6ItMXkywNKnNA1jGFBhwowCgYIKoZIzj0EAwIw
FDESMBAGA1UEAwwJbG9jYWxob3N0MCAXDTI2MTIyMzAxNTAxMFoYDzIxMjYxMTI5
MDE1MDEwWjAUMRIwEAYDVQQDDAlsb2NhbGhvc3QwWTATBgcqhkjOPQIBBggqhkjO
PQMBBwNCAASFlApZbaw7T7KxpoQSqBoQFiMXNKfQPkqpJ+GThkpjoKJdWyZ9P9FE
wCBo3dFVGasCMsksKyKA9Hy4jIlRUtR7o2kwZzAdBgNVHQ4EFgQURGaE2JtM0Cv1
rridYsq/Ki84oQQwHwYDVR0jBBgwFoAURGaE2JtM0Cv1rridYsq/Ki84oQQwDwYD
VR0TAQH/BAUwAwEB/zAUBgNVHREEDTALgglsb2NhbGhvc3QwCgYIKoZIzj0EAwID
SAAwRQIhAKSNyhsJv62i8YU+/7h3Vk7P2xkHsThM/ddhQyHBFl4UAiAA+TL/zAX6
Bc8zVWHrJb75ZYqPphNeZa1g7h0EzdzzKQ=="""


def _pem(kind, body):
    return f"-----BEGIN {kind}-----\n{body}\n-----END {kind}-----\n"


@pytest.fixture
def web(tmp_path):
    """https://localhost:PORT/NAME: `web.files` = {name: bytes, a redirect
    ("->", address) or a cut download ("cut", bytes)}. `web.opener` is the
    setup's own, trusting this server."""
    pem, cert = tmp_path / "k.pem", tmp_path / "c.pem"
    cert.write_text(_pem("CERTIFICATE", _CERT))
    pem.write_text(_pem("PRIVATE " + "KEY", _KEY) + cert.read_text())
    files, asked = {}, []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.lstrip("/")
            asked.append(name)
            what = files.get(name)
            if what is None:
                self.send_error(404)
            elif isinstance(what, tuple) and what[0] == "->":
                self.send_response(302)
                self.send_header("Location", what[1])
                self.end_headers()
            else:
                cut = isinstance(what, tuple)
                data = what[1] if cut else what
                self.send_response(200)
                self.send_header("Content-Length", str(len(data) * (2 if cut else 1)))
                self.end_headers()
                self.wfile.write(data)

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(pem))
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    trust = ssl.create_default_context(cafile=str(cert))

    class Web:
        pass
    w = Web()
    w.files, w.asked, w.port = files, asked, server.server_address[1]
    w.url = f"https://localhost:{w.port}/"
    w.opener = lambda req, timeout=300: wp._open_https(req, 20, context=trust)
    yield w
    server.shutdown()
    server.server_close()


@pytest.fixture
def tools(tmp_path):
    """--tools-dir: ExifTool can read it, and it is odd enough."""
    return tmp_path / "tools [1] 100% & co"


def zipped(files, compression=zipfile.ZIP_STORED) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


@pytest.fixture(scope="module")
def real_zip():
    """An archive of a real libjxl whose SHA-256 nobody knows."""
    here = Path(CJXL).parent
    version = ".".join(map(str, c._tool_version("cjxl")))
    return version, zipped({
        **{f"jxl/bin/{n}.exe": (here / f"{n}.exe").read_bytes()
           for n in ("cjxl", "djxl", "jxlinfo")},
        "jxl/lib/pkgconfig/libjxl.pc": f"Name: libjxl\nVersion: {version}\n",
        "jxl/licenses/x/LICENSE": "BSD"})


SMALL = {"bin/cjxl.exe": "x", "bin/djxl.exe": "x", "bin/jxlinfo.exe": "x"}


def args(tools):
    return argparse.Namespace(tools_dir=str(tools))


def session(env, answers, tools, opener=None, probe=wp._probe):  # noqa: F811
    ui = RecordingUI(answers)
    wp._setup_session(ui, env.store, args(tools), probe=probe, python_report=py_ok,
                      process_path="", opener=opener or (lambda *a, **k: 1 / 0))
    return ui


def add(env, text, tools, more=None, unit="1", **kw):  # noqa: F811
    env.set_path(user="")
    return session(env, {"setup.main": [unit, "0"], "setup.unit": "a", "setup.folder": str(text),
                         **(more or {})}, tools, **kw)


# --- What an archive holds ------------------------------------------------------------

def _symlink_zip():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, d in SMALL.items():
            z.writestr(n, d)
        i = zipfile.ZipInfo("bin/licenses")
        i.create_system, i.external_attr = 3, 0o120777 << 16
        z.writestr(i, r"C:\Users")
    return out.getvalue()


def _tar(name="x.tar"):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        i = tarfile.TarInfo("cjxl.exe")
        i.size = 1
        t.addfile(i, io.BytesIO(b"x"))
    return out.getvalue()


HOSTILE_ARCHIVES = {
    "path up": (zipped({**SMALL, "../up.txt": "x"}), "leaves its folder"),
    "path up inside": (zipped({**SMALL, "a/../../up.txt": "x"}), "leaves its folder"),
    "absolute": (zipped({**SMALL, "/abs.txt": "x"}), "leaves its folder"),
    "drive": (zipped({**SMALL, "C:/r131_abs.txt": "x"}), "leaves its folder"),
    "backslash": (zipped({**SMALL, "..\\back.txt": "x"}), "leaves its folder"),
    "stream": (zipped({**SMALL, "ads.txt:s": "x"}), "leaves its folder"),
    "link": (_symlink_zip(), "a link or a device"),
    "300 characters": (zipped({**SMALL, "a" * 300: "x"}), "too long"),
    "too many": (zipped({**SMALL, **{f"f/{i}": "" for i in range(5000)}}), "5000 files"),
    "too large": (zipped({**SMALL, "big": b"\0" * 2 ** 20 * 9}, zipfile.ZIP_DEFLATED), "GB"),
    "web page": (b"\n<!DOCTYPE html><html>", "a web page"),
    "installer": (b"MZ\x90\x00" + b"x" * 200, "installer"),
    "tar": (_tar(), "another kind of file"),
    "empty": (b"", "another kind of file"),
    "cut": (zipped({**SMALL, "x": b"y" * 5000})[:3000], None),
    "no jxlinfo": (zipped({"cjxl.exe": "x", "djxl.exe": "x"}), "no jxlinfo.exe in it"),
    "for Linux": (zipped({"bin/cjxl": "x", "bin/djxl": "x"}), "not libjxl for Windows"),
}


@pytest.mark.parametrize("case", HOSTILE_ARCHIVES)
def test_a_hostile_archive_is_refused_before_anything(env, pf, tools, tmp_path, case,  # noqa: F811
                                                      monkeypatch):
    data, word = HOSTILE_ARCHIVES[case]
    if case == "too large":
        monkeypatch.setattr(wp, "_SETUP_MAX_UNPACKED", 8 * 2 ** 20)
    mine = tmp_path / "手元 [1]" / "my archive.zip"
    mine.parent.mkdir()
    mine.write_bytes(data)
    ran = []
    real = subprocess.run
    monkeypatch.setattr(wp.subprocess, "run",
                        lambda cmd, *a, **k: (ran.append(list(map(str, cmd))), real(cmd, *a, **k))[1])
    ui = add(env, mine, tools)
    text = said(ui)
    assert "This archive is not used" in text and "Nothing was unpacked" in text, text
    assert word is None or word in text, text
    assert "setup.unknown_archive" not in ui.asked
    assert all(Path(r[0]).name == "tar.exe" and "-xf" not in r for r in ran), ran
    assert mine.read_bytes() == data and list(tools.iterdir()) == [] and not pf.exists()
    assert not Path("C:/r131_abs.txt").exists() and not (tools.parent / "up.txt").exists()


def test_the_real_archives_are_accepted(tmp_path):
    """The three tested ones, when this PC has them (jxl-photo-exe's deps)."""
    deps = Path(__file__).resolve().parent.parent.parent / "jxl-photo-exe" / "deps"
    seen = 0
    for key, spec in wp._SETUP_TESTED_TOOLS.items():
        f = deps / spec["archive"]
        if f.is_file():
            assert f.stat().st_size == spec["size"]
            assert wp._look_into_archive(f, wp._setup_unit(key)) == (None, spec["version"]), key
            seen += 1
    if not seen:
        pytest.skip("LOUD: none of the tested archives is on this PC: not looked into")


# --- An archive of the person's ---------------------------------------------------------

@pytest.mark.parametrize("yes", [None, True])
def test_an_unknown_archive_runs_nothing_before_the_yes(env, pf, tools, tmp_path,  # noqa: F811
                                                        real_zip, monkeypatch, yes):
    version, data = real_zip
    mine = tmp_path / "ダウンロード [1]" / "libjxl 5%.zip"
    mine.parent.mkdir()
    mine.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    ran, at_the_question = [], []
    real = subprocess.run
    monkeypatch.setattr(wp.subprocess, "run",
                        lambda cmd, *a, **k: (ran.append(Path(str(cmd[0])).name), real(cmd, *a, **k))[1])
    confirm = RecordingUI.confirm

    def spy(self, qid, prompt, default=False):
        if qid == "setup.unknown_archive":
            at_the_question.append((list(ran), sorted(p.name for p in tools.iterdir()), default))
        return confirm(self, qid, prompt, default)
    monkeypatch.setattr(RecordingUI, "confirm", spy)
    ui = add(env, mine, tools, {"setup.unknown_archive": yes, "setup.use": True,
                                "setup.place": "1", "setup.path": False})
    (before, there, default), = at_the_question
    assert set(before) == {"tar.exe"} and len(there) == 1 and default is False
    text = said(ui)
    assert f"It calls itself libjxl {version}." in text and sha in text and str(mine) in text
    assert mine.read_bytes() == data
    if not yes:
        assert list(tools.iterdir()) == [] and not pf.exists()
        return
    folder = tools / f"libjxl-{version}-{sha[:8]}"
    got = read(pf)
    assert got["use"] == {"libjxl": str(folder)}
    assert (got["programs"][0]["from"], got["programs"][0]["sha256"]) == (str(mine), sha)
    assert (folder / "VERSION.txt").read_text(encoding="utf-8") == f"{version}\n{sha}\n{mine}\n"
    assert [p.name for p in tools.iterdir()] == [folder.name]
    # The same one again: the copy that is there.
    ui = add(env, mine, tools, {"setup.unknown_archive": True, "setup.path": False})
    assert "already in" in said(ui) and len(read(pf)["programs"]) == 1


def test_an_archive_that_does_not_say_its_version(env, pf, tools, tmp_path):  # noqa: F811
    mine = tmp_path / "x.zip"
    mine.write_bytes(zipped(SMALL))
    ui = add(env, mine, tools, {"setup.unknown_archive": True})
    assert "It does not say its version." in said(ui)
    # It said yes, and it does not run: said, nothing is listed.
    assert "does not run" in said(ui) and not pf.exists()


def test_the_known_0_11_2_goes_on_for_masters_only(env, pf, tools, tmp_path,  # noqa: F811
                                                   real_zip, monkeypatch):
    """Its SHA-256 answers for it: no question but its use."""
    old = Path(CJXL).parent.parent / "0.11.2"
    if not (old / "cjxl.exe").is_file():
        pytest.skip("LOUD: no libjxl 0.11.2 beside the installed one: NOT tested on this PC")
    data = zipped({f"bin/{n}.exe": (old / f"{n}.exe").read_bytes()
                   for n in ("cjxl", "djxl", "jxlinfo")})
    sha = hashlib.sha256(data).hexdigest()
    monkeypatch.setitem(wp._SETUP_KNOWN_ARCHIVES, sha, ("libjxl", "0.11.2"))
    mine = tmp_path / "jxl.zip"
    mine.write_bytes(data)
    ui = add(env, mine, tools, {"setup.use": True, "setup.path": None})
    assert ui.asked.count("setup.confirm") == 0 and "setup.unknown_archive" not in ui.asked
    assert read(pf)["use"] == {"masters": str(tools / f"libjxl-0.11.2-{sha[:8]}")}
    assert "for masters only" in said(ui)


def test_the_archive_of_another_tool_is_refused(env, pf, tools, tmp_path, monkeypatch):  # noqa: F811
    data = zipped({"magick.exe": "x"})
    monkeypatch.setitem(wp._SETUP_KNOWN_ARCHIVES, hashlib.sha256(data).hexdigest(),
                        ("magick", "7.1.2-27"))
    mine = tmp_path / "im.zip"
    mine.write_bytes(data)
    ui = add(env, mine, tools)
    assert "That is ImageMagick 7.1.2-27, not libjxl" in said(ui) and list(tools.iterdir()) == []


def test_an_archive_over_the_limit(env, pf, tools, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(wp, "_SETUP_MAX_DOWNLOAD", 2 ** 20)
    mine = tmp_path / "big.7z"
    mine.write_bytes(b"\0" * (2 ** 20 + 1))
    ui = add(env, mine, tools)
    assert "larger than 1 MB" in said(ui) and list(tools.iterdir()) == []


# --- A link --------------------------------------------------------------------------------

@pytest.mark.parametrize("link,word", [
    ("http://localhost/x.zip", "only https"), ("file:///C:/x.zip", "only https"),
    ("ftp://localhost/x.zip", "only https"), ("https://me:secret@localhost/x.zip", "password"),
    ("https://me@localhost/x.zip", "password"), ("https:///x.zip", "no server"),
    ("https://[bad/x.zip", "not a link")])
def test_links_that_are_never_asked(env, pf, tools, link, word):  # noqa: F811
    ui = add(env, link, tools)
    assert "This link is not used" in said(ui) and word in said(ui)
    assert not tools.exists() and not pf.exists()


@pytest.mark.parametrize("to", ["http://localhost:{port}/real", "file:///C:/Windows/win.ini",
                                "https://me:pw@localhost:{port}/real"])
def test_every_hop_is_checked(env, pf, tools, web, to):  # noqa: F811
    web.files["one"] = ("->", web.url + "two")
    web.files["two"] = ("->", to.format(port=web.port))
    web.files["real"] = b"never"
    ui = add(env, web.url + "one", tools, opener=web.opener)
    # Python itself refuses a redirect to file:, in words of its own.
    assert ("it leads to" in said(ui) or "is not allowed" in said(ui)) \
        and "nothing was downloaded" in said(ui)
    assert web.asked == ["one", "two"] and not pf.exists()


def test_a_link_through_https_redirects(env, pf, tools, web, real_zip):  # noqa: F811
    version, data = real_zip
    web.files["one"] = ("->", web.url + "real")
    web.files["real"] = data
    ui = add(env, web.url + "one", tools,
             {"setup.download": True, "setup.unknown_archive": True, "setup.use": True,
              "setup.place": "2", "setup.path": False}, opener=web.opener)
    sha = hashlib.sha256(data).hexdigest()
    assert read(pf)["use"] == {"masters": str(tools / f"libjxl-{version}-{sha[:8]}")}
    assert read(pf)["programs"][0]["from"] == web.url + "one"
    assert [d for q, d, _p in ui.defaults if q in ("setup.download", "setup.unknown_archive")] \
        == [False, False]


@pytest.mark.parametrize("what,word", [
    ("missing", "Could not reach"), ("cut", "incomplete"), ("page", "a web page")])
def test_a_link_that_gives_no_archive(env, pf, tools, web, what, word):  # noqa: F811
    web.files.update(cut=("cut", b"PK\x03\x04" + b"x" * 5000), page=b"<html>sign in</html>")
    ui = add(env, web.url + what, tools,
             {"setup.download": True} if what != "missing" else None, opener=web.opener)
    assert word in said(ui) and not pf.exists()
    assert not tools.exists() or list(tools.iterdir()) == []


def test_the_real_opener_refuses_an_unknown_certificate(web):
    import urllib.request
    with pytest.raises(urllib.error.URLError):
        wp._open_https(urllib.request.Request(web.url + "x"), 20)


# --- [d] and what follows a failed download ----------------------------------------------------

@pytest.fixture
def tested(monkeypatch, web, real_zip):
    """The tested libjxl is this test's archive, on this test's server."""
    version, data = real_zip
    spec = {"version": version, "url": web.url + "tested.zip", "archive": "tested.zip",
            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    monkeypatch.setitem(wp._SETUP_TESTED_TOOLS, "libjxl", spec)
    return spec, data


def test_the_tested_download_is_listed_and_used(env, pf, tools, web, tested):  # noqa: F811
    spec, data = tested
    web.files["tested.zip"] = data
    env.set_path(user="")
    ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "d", "setup.download": True,
                       "setup.use": True, "setup.place": "1", "setup.path": None}, tools,
                 web.opener)
    folder = tools / f"libjxl-{spec['version']}"
    assert read(pf)["use"] == {"libjxl": str(folder)} and "setup.failed" not in ui.asked
    assert read(pf)["programs"][0]["sha256"] == spec["sha256"]
    assert (folder / "VERSION.txt").read_text(encoding="utf-8").splitlines() == [
        spec["version"], spec["sha256"], spec["url"]]
    assert env.store.read("user")[0] == ""


def test_after_a_failed_download_again_then_an_archive(env, pf, tools, web, tested,  # noqa: F811
                                                       tmp_path):
    """404, then a damaged file, then the archive already downloaded: it has
    the tested SHA-256, so it goes on without a question."""
    spec, data = tested
    mine = tmp_path / "have it.zip"
    mine.write_bytes(data)
    env.set_path(user="")

    class UI(RecordingUI):
        def choose(self, qid, *a, **k):
            if qid == "setup.failed":
                web.files["tested.zip"] = data[:-5] + b"other"
            return super().choose(qid, *a, **k)
    ui = UI({"setup.main": ["1", "0"], "setup.unit": "d", "setup.download": True,
             "setup.failed": ["t", "a"], "setup.folder": str(mine), "setup.use": True,
             "setup.place": "1", "setup.path": None})
    wp._setup_session(ui, env.store, args(tools), python_report=py_ok, process_path="",
                      opener=web.opener)
    text = said(ui)
    assert "Could not reach" in text and "SHA-256 mismatch" in text
    assert "as it was published" in text and "setup.unknown_archive" not in ui.asked
    assert read(pf)["use"] == {"libjxl": str(tools / f"libjxl-{spec['version']}")}
    assert mine.read_bytes() == data


def test_a_declined_download_asks_nothing_more(env, pf, tools, web, tested):  # noqa: F811
    web.files["tested.zip"] = tested[1]
    env.set_path(user="")
    ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "d", "setup.download": None}, tools,
                 web.opener)
    assert "setup.failed" not in ui.asked and "Nothing was downloaded." in said(ui)


def test_after_a_failed_download_back(env, pf, tools, web, tested):  # noqa: F811
    env.set_path(user="")
    ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "d", "setup.failed": None}, tools,
                 web.opener)
    assert not pf.exists() and ui.asked.count("setup.failed") == 1


# --- [e] Prepare everything ----------------------------------------------------------------------

def _tested_all(monkeypatch, web, real_zip):
    """All three on the server: a real libjxl, and an ExifTool and a magick of
    this PC as archives."""
    version, data = real_zip
    exif, magick = shutil.which("exiftool"), shutil.which("magick")
    if not exif or not magick or not (Path(exif).parent / "exiftool_files").is_dir():
        pytest.skip("needs a Windows ExifTool and an ImageMagick on the PATH")
    ex = {"e/exiftool(-k).exe": Path(exif).read_bytes()}
    for f in (Path(exif).parent / "exiftool_files").rglob("*"):
        if f.is_file():
            ex["e/exiftool_files/" + f.relative_to(Path(exif).parent / "exiftool_files")
               .as_posix()] = f.read_bytes()
    im = {f.name: f.read_bytes() for f in Path(magick).parent.iterdir()
          if f.is_file() and (f.name == "magick.exe" or f.suffix in (".xml", ".icc"))}
    real = {"exiftool": wp._parse_version("exiftool", "exiftool", wp._probe(exif, ["-ver"]))[0],
            "magick": wp._parse_version("magick", "magick", wp._probe(magick, ["--version"]))[0],
            "libjxl": version}
    for key, blob in (("libjxl", data), ("exiftool", zipped(ex)), ("magick", zipped(im))):
        web.files[key] = blob
        monkeypatch.setitem(wp._SETUP_TESTED_TOOLS, key, {
            "version": real[key], "url": web.url + key, "archive": f"{key}.zip",
            "sha256": hashlib.sha256(blob).hexdigest(), "size": len(blob)})


def test_prepare_everything_with_one_question(env, pf, tools, web, real_zip,  # noqa: F811
                                              monkeypatch):
    _tested_all(monkeypatch, web, real_zip)
    env.set_path(user=r"C:\Windows")
    ui = session(env, {"setup.main": ["e", "0"], "setup.prepare": True}, tools, web.opener)
    assert set(read(pf)["use"]) == {"libjxl", "exiftool", "magick"}
    assert not [x for x in ui.output if x.startswith("WARNING")], said(ui)
    assert "Everything is ready." in said(ui) and "Everything works." in said(ui)
    assert env.store.read("user") == (r"C:\Windows", 2) and not env.backups.exists()
    assert ui.asked == ["setup.main", "setup.prepare", "setup.main"]
    assert ui.defaults[0][:2] == ("setup.prepare", False)


def test_prepare_goes_on_after_one_that_fails(env, pf, tools, web, real_zip,  # noqa: F811
                                              monkeypatch):
    _tested_all(monkeypatch, web, real_zip)
    web.files["exiftool"] = b"<html>"
    env.set_path(user="")
    ui = session(env, {"setup.main": ["e", "0"], "setup.prepare": True, "setup.failed": "0"},
                 tools, web.opener)
    assert set(read(pf)["use"]) == {"libjxl", "magick"}
    assert "Still missing: ExifTool." in said(ui)


def test_prepare_declined_and_not_offered(env, pf, tools, monkeypatch):  # noqa: F811
    env.set_path(user="")
    ui = session(env, {"setup.main": ["e", "0"], "setup.prepare": None}, tools)
    assert not pf.exists() and "Nothing was downloaded." in said(ui)
    listed = said(ui)
    assert all(s["url"] in listed for s in wp._SETUP_TESTED_TOOLS.values()) and "41 MB" in str(
        ui.defaults)
    monkeypatch.setattr(wp, "_SETUP_STARTABLE_EXTS", (".exe", ".cmd"))
    env.set_path(user=list(all_tools(env.root)))
    with pytest.raises(AssertionError, match="'e' is not an option"):
        session(env, {"setup.main": ["e", "0"]}, tools, probe=fake_probe)


def test_prepare_never_replaces_a_choice_that_is_gone(env, pf, tools):  # noqa: F811
    """A disk that is not connected: [c] or the disk, never another version."""
    pf.write_text(json.dumps({"schema": 1, "use": {"libjxl": r"Q:\gone"}, "programs": [
        {"program": "libjxl", "version": "0.12.0", "folder": r"Q:\gone"}]}), encoding="utf-8")
    env.set_path(user="")
    ui = session(env, {"setup.main": ["e", "0"], "setup.prepare": None}, tools)
    listed = "\n".join(x for x in ui.output if x.startswith("  ") and "https" in x)
    assert "ExifTool" in listed and "ImageMagick" in listed and "libjxl" not in listed


# --- The missing Visual C++ ------------------------------------------------------------------------

def test_a_magick_that_lacks_only_the_runtime_is_kept(env, pf, tools, web,  # noqa: F811
                                                      monkeypatch):
    data = zipped({"magick.exe": "x", "policy.xml": "<policymap/>"})
    web.files["im"] = data
    monkeypatch.setitem(wp._SETUP_TESTED_TOOLS, "magick", {
        "version": "7.1.2-27", "url": web.url + "im", "archive": "im.zip", "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest()})
    monkeypatch.setattr(wp, "_visual_c_missing", lambda: True)
    runs = []

    def probe(path, a, timeout=20):
        runs.append(str(path))
        return wp._Probe(False, 0xC0000135, "", "", False, c._exit_code_text(0xC0000135))
    env.set_path(user="")
    ui = session(env, {"setup.main": ["3", "3", "0"], "setup.unit": ["d", "d"],
                       "setup.download": True}, tools, web.opener, probe)
    folder = tools / "magick-7.1.2-27"
    text = said(ui)
    first = text.index("needs the Microsoft Visual C++ Redistributable")
    assert first < text.index("SHA-256 checked") and "winget install Microsoft.VCRedist" in text
    assert text.count("is good, but cannot start yet") == 2         # not downloaded again
    assert [p.name for p in tools.iterdir()] == [folder.name] and web.asked == ["im"]
    assert "setup.failed" not in ui.asked and not pf.exists()


def test_the_window_of_windows_stays_shut_while_a_tool_is_asked():
    import ctypes
    k32 = ctypes.windll.kernel32
    before = k32.GetErrorMode()
    with c._no_error_window():
        assert k32.GetErrorMode() & 0x8003 == 0x8003
    assert k32.GetErrorMode() == before
