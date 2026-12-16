import os
import base64
import zlib
import fcntl
import json
import platform
import pty
import re
import select
import signal
import struct
import sys
import termios
import time
from pathlib import Path
import subprocess
import tempfile
import unittest


EXECUTABLE = Path(__file__).resolve().parents[1] / "feh3D"


class FetchTests(unittest.TestCase):
    def run_fetch(self, args, home=None, env_overrides=None, input_data=None):
        env = os.environ.copy()
        if home:
            env["HOME"] = str(home)
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [str(EXECUTABLE), *args], env=env, input=input_data,
            capture_output=True, timeout=10
        )

    def run_in_pty(self, args, home, rows, cols, resize_to=None, timeout=10):
        master, slave = pty.openpty()
        proc = None
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            env = os.environ.copy()
            env["HOME"] = str(home)
            proc = subprocess.Popen([str(EXECUTABLE), *args], env=env, stdin=slave,
                                    stdout=slave, stderr=slave, start_new_session=True)
            os.close(slave)
            slave = None
            out, start = b"", time.monotonic()
            while True:
                elapsed = time.monotonic() - start
                if elapsed > timeout:
                    self.fail(f"fetch did not exit within {timeout}s")
                if resize_to and elapsed > 0.5:
                    fcntl.ioctl(master, termios.TIOCSWINSZ,
                                struct.pack("HHHH", resize_to[0], resize_to[1], 0, 0))
                    proc.send_signal(signal.SIGWINCH)
                    resize_to = None
                if select.select([master], [], [], 0.05)[0]:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    out += chunk
                elif proc.poll() is not None:
                    break
            proc.wait(timeout=max(0.1, timeout - (time.monotonic() - start)))
            return out
        finally:
            if slave is not None:
                os.close(slave)
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()
            os.close(master)

    def last_frame_rows(self, out):
        frame = out.decode("utf-8", "replace").split("\x1b[H")[-1]
        frame = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", frame)
        return sum(1 for line in frame.split("\n") if line.strip())

    def test_help_and_version(self):
        self.assertIn(b"Usage:", self.run_fetch(["--help"]).stdout)
        self.assertIn(platform.system().encode(), self.run_fetch(["--version"]).stdout)

    def test_benchmark_repeatable(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            args = ["--benchmark", "--frames", "25"]
            baseline = self.run_fetch(args, home, {"PATH": ""}, input_data=b"quit")
            self.assertEqual(baseline.returncode, 0, baseline.stderr)
            self.assertEqual(baseline.stderr, b"")
            self.assertNotIn(b"\x1b", baseline.stdout)
            self.assertRegex(baseline.stdout, rb"Rendered 25 frames in [0-9.]+ seconds")
            self.assertRegex(baseline.stdout, rb"[0-9.]+ FPS, [0-9.]+ ms/frame")
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "config").write_text("size=invalid\nspin=z\nshading_mode=blocks\n")
            (config_dir / "logo.txt").write_text("@@\n")
            repeated = self.run_fetch(args, home, {"PATH": ""}, input_data=b"")
            self.assertEqual(repeated.returncode, 0, repeated.stderr)
            self.assertEqual(repeated.stderr, b"")
            self.assertEqual(baseline.stdout.splitlines()[-1],
                             repeated.stdout.splitlines()[-1])
            rotated = self.run_fetch(args + ["--rotate-z"], home)
            self.assertEqual(rotated.returncode, 0, rotated.stderr)
            self.assertNotEqual(baseline.stdout.split(b"checksum: ")[-1],
                                rotated.stdout.split(b"checksum: ")[-1])
            blocks = self.run_fetch(args + ["--shading-mode", "blocks"], home)
            self.assertEqual(blocks.returncode, 0, blocks.stderr)
            self.assertNotIn(b"\x1b", blocks.stdout)

    def test_benchmark_frame_limits(self):
        result = self.run_fetch(["--benchmark"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Rendered 1000 frames", result.stdout)
        for args in [["--benchmark", "--frames", "0"],
                     ["--frames", "0", "--benchmark"]]:
            with self.subTest(args=args):
                result = self.run_fetch(args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"positive frame count", result.stderr)
                self.assertEqual(result.stdout, b"")

    def test_duration_limits(self):
        for extra in [[], ["--frames", "0"], ["--frames", "2147483647"]]:
            with self.subTest(extra=extra):
                result = self.run_fetch(["--benchmark", "--duration", "0.1"] + extra)
                self.assertEqual(result.returncode, 0, result.stderr)
                match = re.search(rb"Rendered (\d+) frames in ([0-9.]+) seconds", result.stdout)
                self.assertIsNotNone(match)
                self.assertGreater(int(match[1]), 0)
                self.assertLess(int(match[1]), 2147483647)
                self.assertGreaterEqual(float(match[2]), 0.1)
                self.assertNotIn(b"\x1b", result.stdout)
        result = self.run_fetch(["--duration", "10", "--benchmark", "--frames", "1"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Rendered 1 frames", result.stdout)

        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n")
            result = self.run_fetch(["--no-info", "--duration", "0.1"], home,
                                    input_data=b"")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b[H", result.stdout)
            self.assertTrue(result.stdout.endswith(b"\x1b[?1002l\x1b[?1006l\x1b[?25h"))

    def test_invalid_duration(self):
        for value in ["0", "-1", "nan", "inf", "oops", "1s", "86401"]:
            with self.subTest(value=value):
                result = self.run_fetch(["--benchmark", "--duration", value])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"--duration", result.stderr)
                self.assertEqual(result.stdout, b"")
        result = self.run_fetch(["--duration"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"requires an argument", result.stderr)

    def test_logo_arguments_without_shell(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            stub = home / "fastfetch"
            log = home / "arguments.jsonl"
            marker = home / "injected"
            stub.write_text(
                f"#!{sys.executable}\n"
                "import json, os, sys\n"
                "with open(os.environ['FETCH_TEST_LOG'], 'a') as log:\n"
                "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                "if '--print-logos' in sys.argv:\n"
                "    print('gentoo:\\n@@@')\n"
                "elif os.environ['FETCH_TEST_MODE'] == 'colored':\n"
                "    print('@@@')\n"
                "elif os.environ['FETCH_TEST_MODE'] == 'large':\n"
                "    print('@@@\\n' * 2000)\n"
                "print('suppressed stderr', file=sys.stderr)\n"
            )
            stub.chmod(0o755)
            env = {"PATH": str(home), "FETCH_TEST_LOG": str(log),
                   "FETCH_TEST_MODE": "colored"}
            for name in ["gentoo", "name with spaces", "name'with\"quotes",
                         "x" * 300,
                         f"gentoo; printf injected > {marker}; #",
                         f"$(printf injected > {marker})",
                         f"`printf injected > {marker}`"]:
                with self.subTest(name=name):
                    log.unlink(missing_ok=True)
                    result = self.run_fetch(
                        ["--logo", name, "--no-info", "--frames", "1"], home, env
                    )
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")
                    self.assertFalse(marker.exists())
                    self.assertEqual(
                        [json.loads(line) for line in log.read_text().splitlines()],
                        [["-c", "none", "-l", name, "-s", "break", "--pipe", "false"]],
                    )
            for mode in ["fallback", "large", "missing"]:
                with self.subTest(mode=mode):
                    log.unlink(missing_ok=True)
                    env["FETCH_TEST_MODE"] = mode
                    if mode == "missing":
                        stub.unlink()
                    result = self.run_fetch(
                        ["--logo", "gentoo", "--no-info", "--frames", "1"], home, env
                    )
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")
                    self.assertTrue(result.stdout)
                    if mode == "fallback":
                        calls = [json.loads(line) for line in log.read_text().splitlines()]
                        self.assertEqual(len(calls), 2)
                        self.assertEqual(calls[1], ["-c", "none", "--print-logos"])

    def test_invalid_arguments(self):
        for args in [
            ["--frames", "-1"], ["--frames", "junk"], ["--frames", "2147483648"],
            ["--frames", "1.5"], ["--height", "0"], ["--height", "201"],
            ["--size", "nan"], ["--size", "0.4"], ["--size", "5.1"],
            ["--depth", "inf"], ["--depth", "0"], ["--depth", "10.1"],
            ["--speed", "1junk"], ["--speed", "1e9999"], ["--speed", "1001"],
            ["--logo"], ["--unknown"],
        ]:
            with self.subTest(args=args):
                result = self.run_fetch(args)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)

    def test_show_title(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("  XX  \nXXXXXX\n  XX  \n")
            config = config_dir / "config"
            for value in [None, "1", "yes", "true", "0", "no", "false", "0 (hide title)"]:
                for box in [0, 1]:
                    with self.subTest(value=value, box=box):
                        settings = f"box={box}\nseparator=~\ncustom_Test=visible\n"
                        if value is not None:
                            settings += f"show_title={value}\n"
                        config.write_text(settings)
                        result = self.run_fetch(
                            ["--frames", "1", "--height", "20", "--shading-chars", "X"], home
                        )
                        self.assertEqual(result.returncode, 0)
                        output = re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]", b"", result.stdout)
                        shown = value in [None, "1", "yes", "true"]
                        self.assertEqual(b"@" in output, shown)
                        self.assertEqual(b"~~" in output, shown)
                        self.assertIn(b"Test: visible", output)
                        self.assertEqual("╭".encode() in output, bool(box))

    def test_custom_appearance(self):
        with tempfile.TemporaryDirectory(prefix="feh3D-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n")
            config = config_dir / "config"
            config.write_text(
                "title=siLinux\nseparator=~\ngroup_separator=─\n"
                "custom_colon=0\nbox=1\nbox_thickness=thick\n"
                "box_edges=sharp\nbox_style=dashed\n"
                "custom_Test=visible\n---\ncustom_Again=value\n"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]", b"", result.stdout)
            self.assertIn(b"siLinux", output)
            self.assertIn(b"~~~~~~~", output)
            self.assertIn(b"Test visible", output)
            self.assertIn(b"Again value", output)
            self.assertNotIn(b"Test:", output)
            self.assertIn("┏".encode(), output)
            self.assertIn("╍".encode(), output)
            self.assertIn("╏".encode(), output)
            self.assertIn("─".encode(), output)

    def test_box_styles(self):
        with tempfile.TemporaryDirectory(prefix="feh3D-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n")
            config = config_dir / "config"
            settings = [
                ("thin", "rounded", "solid", "╭", "─", "│"),
                ("thin", "sharp", "solid", "┌", "─", "│"),
                ("thick", "sharp", "solid", "┏", "━", "┃"),
                ("thin", "sharp", "dashed", "┌", "╌", "╎"),
                ("thick", "sharp", "dotted", "┏", "┅", "┇"),
                ("thick", "rounded", "solid", "┏", "━", "┃"),
                ("thick", "rounded", "double", "╔", "═", "║"),
            ]
            for thickness, edges, style, corner, horizontal, vertical in settings:
                with self.subTest(thickness=thickness, edges=edges, style=style):
                    config.write_text(
                        f"show_title=0\nbox=1\nbox_thickness={thickness}\n"
                        f"box_edges={edges}\nbox_style={style}\ncustom_Test=visible\n"
                    )
                    result = self.run_fetch(["--frames", "1"], home)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(corner.encode(), result.stdout)
                    self.assertIn(horizontal.encode(), result.stdout)
                    self.assertIn(vertical.encode(), result.stdout)

    def test_legacy_config_fallback(self):
        with tempfile.TemporaryDirectory(prefix="feh3D-test-") as directory:
            home = Path(directory)
            old_config_dir = home / ".config" / "fetch"
            old_config_dir.mkdir(parents=True)
            (old_config_dir / "logo.txt").write_text("@@@\n")
            (old_config_dir / "config").write_text(
                "show_title=0\ncustom_Legacy=loaded\n"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]", b"", result.stdout)
            self.assertIn(b"Legacy: loaded", output)

    def test_shading_and_cli_precedence(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("  @@  \n@@@@@@\n  @@  \n", encoding="utf-8")
            config = config_dir / "config"
            config.write_text("size=1\ndepth=1\nspeed=1\nheight=20\n")
            args = ["--no-info", "--frames", "3", "--no-color"]
            baseline = self.run_fetch(args, home)
            self.assertEqual(baseline.returncode, 0)
            self.assertNotIn(b"\x00", baseline.stdout)
            config.write_text("size=2\ndepth=2\nspeed=2\nheight=30\n")
            override = self.run_fetch(
                args + ["--size", "1", "--depth", "1", "--speed", "1", "--height", "20"], home
            )
            self.assertEqual(override.stdout, baseline.stdout)
            for mode in ["ascii", "blocks", "sextants"]:
                with self.subTest(mode=mode):
                    result = self.run_fetch(args + ["--shading-mode", mode], home)
                    self.assertEqual(result.returncode, 0)
                    self.assertTrue(result.stdout)

    def test_zero_and_negative_config_speed(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("  @@  \n@@@@@@\n  @@  \n")
            config = config_dir / "config"
            args = ["--no-info", "--frames", "3", "--no-color"]
            for speed in ["0", "-20"]:
                with self.subTest(speed=speed):
                    config.write_text("speed=20\n")
                    baseline = self.run_fetch(args + ["--speed", speed], home)
                    config.write_text(f"speed={speed}\n")
                    configured = self.run_fetch(args, home)
                    self.assertEqual(baseline.returncode, 0)
                    self.assertEqual(configured.returncode, 0)
                    self.assertEqual(configured.stdout, baseline.stdout)

    def test_rotation_cli_precedence(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@    \n@@@@@@\n  @@  \n")
            config = config_dir / "config"
            args = ["--no-info", "--frames", "3", "--no-color", "--speed", "20"]
            for axis, config_axis in [("x", "yz"), ("y", "xz"), ("z", "xy")]:
                with self.subTest(axis=axis):
                    config.write_text("")
                    baseline = self.run_fetch(args + [f"--rotate-{axis}"], home)
                    config.write_text(f"spin={config_axis}\n")
                    override = self.run_fetch(args + [f"--rotate-{axis}"], home)
                    self.assertEqual(baseline.returncode, 0)
                    self.assertEqual(override.returncode, 0)
                    self.assertEqual(override.stdout, baseline.stdout)

            config.write_text("")
            default_spin = self.run_fetch(args, home)
            rot_z_flag = self.run_fetch(args + ["--rotate-z"], home)
            config.write_text("spin=z\n")
            rot_z_cfg = self.run_fetch(args, home)
            self.assertEqual(rot_z_cfg.returncode, 0)
            self.assertEqual(rot_z_cfg.stdout, rot_z_flag.stdout)
            self.assertNotEqual(rot_z_cfg.stdout, default_spin.stdout)

            config.write_text("spin=xyz\n")
            rot_xyz_cfg = self.run_fetch(args, home)
            self.assertEqual(rot_xyz_cfg.returncode, 0)
            self.assertNotEqual(rot_xyz_cfg.stdout, default_spin.stdout)
            self.assertNotEqual(rot_xyz_cfg.stdout, rot_z_cfg.stdout)

    def test_invalid_config_numbers(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("  @@  \n@@@@@@\n  @@  \n")
            config = config_dir / "config"
            args = ["--no-info", "--frames", "3", "--no-color"]
            baseline = self.run_fetch(args, home)
            self.assertEqual(baseline.returncode, 0)
            for key, value in [("height", "0"), ("size", "nan"),
                               ("depth", "inf"), ("speed", "1junk")]:
                with self.subTest(key=key):
                    config.write_text(f"{key}={value}\n")
                    result = self.run_fetch(args, home)
                    self.assertEqual(result.returncode, 0)
                    self.assertIn(key.encode(), result.stderr)
                    self.assertEqual(result.stdout, baseline.stdout)

    def test_minimal_logos(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            for logo in ["@\n", "@@@\n", "@\n@\n@\n"]:
                with self.subTest(logo=logo):
                    (config_dir / "logo.txt").write_text(logo)
                    result = self.run_fetch(["--no-info", "--frames", "1"], home)
                    self.assertEqual(result.returncode, 0)
                    self.assertTrue(result.stdout)

    def test_truncated_utf8_info(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("# distro: gentoo\n@@@\n")
            (config_dir / "config").write_text("---\n" * 29 + "locale\n")
            for prefix in range(4):
                with self.subTest(prefix=prefix):
                    result = self.run_fetch(
                        ["--frames", "1"], home, {"LANG": "A" * prefix + "😀" * 250}
                    )
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")
                    result.stdout.decode("utf-8")

    def test_terminal_controls_in_config(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("# distro: gentoo\n@@@\n")
            payload = (b"\x1b]52;c;YXVkaXQ=\x07\x1bPpayload\x1b\\"
                       b"\x9d52;c;YXVkaXQ=\x07\r")
            for box in [0, 1]:
                with self.subTest(box=box):
                    (config_dir / "config").write_bytes(
                        f"show_title=0\nbox={box}\ncustom_Test=".encode()
                        + "é█\x1b[31mvisible\x1b[0m".encode() + payload + b"\n"
                    )
                    result = self.run_fetch(["--frames", "1"], home)
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")
                    self.assertIn("é█\x1b[31mvisible\x1b[0m".encode(), result.stdout)
                    for control in [b"\x1b]", b"\x1bP", b"\x07", b"\x9d52;", b"\r"]:
                        self.assertNotIn(control, result.stdout)
                    result.stdout.decode("utf-8")
            for key in ["size", "height", "shading_mode"]:
                with self.subTest(diagnostic=key):
                    (config_dir / "config").write_bytes(key.encode() + b"=" + payload + b"\n")
                    result = self.run_fetch(["--frames", "1"], home)
                    for control in [b"\x1b]", b"\x1bP", b"\x07", b"\x9d52;", b"\r"]:
                        self.assertNotIn(control, result.stderr)

    def test_color_validation(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("# distro: gentoo\n@@@\n")
            config = config_dir / "config"
            settings = "show_title=0\ncustom_Test=visible\n"
            config.write_text(settings)
            baseline = self.run_fetch(["--frames", "1"], home)
            for key in ["label_color", "logo_inner", "logo_outer"]:
                for value in ["31J", "31m\x1b]52;c;YXVkaXQ=\x07", "9" * 64, ""]:
                    with self.subTest(key=key, value=value):
                        config.write_text(settings + f"{key}={value}\n")
                        result = self.run_fetch(["--frames", "1"], home)
                        self.assertEqual(result.returncode, 0)
                        self.assertIn(key.encode(), result.stderr)
                        self.assertEqual(result.stdout, baseline.stdout)
            for value in ["red", "38;5;123", "38;2;1;2;3", "38;2;255;181;150"]:
                with self.subTest(valid_color=value):
                    config.write_text(settings + f"label_color={value}\n")
                    result = self.run_fetch(["--frames", "1"], home)
                    code = "31" if value == "red" else value
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")
                    self.assertIn(f"\x1b[1;{code}mTest".encode(), result.stdout)

    def test_escape_number_limits(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_bytes(
                b"# distro: gentoo\n\x1b[" + b"9" * 100 + b"m@@@\n"
            )
            args = ["--no-info", "--frames", "1"]
            result = self.run_fetch(args, home)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, b"")
            for payload in [
                b"\x1b[<" + b"9" * 20 + b";1;1M",
                b"\x1b[<0;1;1M\x1b[<32;" + b"9" * 20 + b";1M",
                b"\x1b[<0;1;1M\x1b[<32;1;" + b"9" * 20 + b"M",
                b"\x1b[<0;",
                b"\x1b[<" + b"0" * 200,
                b"\x1b[<" + b"0" * 125,
            ]:
                with self.subTest(payload=payload):
                    result = self.run_fetch(args, home, input_data=payload)
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, b"")

    def test_size_kept_after_resize(self):
        with tempfile.TemporaryDirectory(prefix="fetch-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text(("@" * 30 + "\n") * 12)
            args = ["--no-info", "--no-color", "--rotate-y", "--size", "1.5",
                    "--height", "24", "--frames", "30"]
            fresh = self.last_frame_rows(self.run_in_pty(args, home, 30, 80))
            resized = self.last_frame_rows(
                self.run_in_pty(args, home, 20, 80, resize_to=(30, 80)))
            self.assertGreater(fresh, 0)
            self.assertLessEqual(abs(resized - fresh), 1)


    def test_id_based_config_without_persistent_shell(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-id-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n", encoding="utf-8")
            config = config_dir / "config"
            base = (
                "show_title=0\n"
                "os#primary-os\n"
                "---#hardware\n"
                "custom_Status#status=Running\n"
                "custom_colon=1\n"
                "custom_colon_Status=1\n"
                "group_separator=─\n"
                "group_separator#hardware=═\n"
            )
            config.write_text(base + "custom_colon#status=0\n", encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", result.stdout).decode("utf-8", "replace")
            self.assertIn("Status Running", output)
            self.assertNotIn("Status: Running", output)
            self.assertIn("═", output)
            config.write_text(base + "custom_colon#status=1\n", encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", result.stdout).decode("utf-8", "replace")
            self.assertIn("Status: Running", output)


    def test_label_colors_by_name_and_id(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-colors-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n", encoding="utf-8")
            config = config_dir / "config"
            base = (
                "show_title=0\n"
                "label_color=magenta\n"
                "os#system-id\n"
                "cpu#processor-id\n"
                "custom_Status#status-id=Ready\n"
                "custom_Test=Done\n"
                "label_color_OS=green\n"
                "label_color#system-id=red\n"
                "label_color#processor-id=cyan\n"
                "label_color_Status=yellow\n"
                "label_color#status-id=blue\n"
                "label_color_Test=white\n"
            )
            config.write_text(base, encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b[1;31mOS", result.stdout)
            self.assertNotIn(b"\x1b[1;32mOS", result.stdout)
            self.assertIn(b"\x1b[1;36mCPU", result.stdout)
            self.assertIn(b"\x1b[1;34mStatus", result.stdout)
            self.assertIn(b"\x1b[1;37mTest", result.stdout)
            # Invalid ANSI overrides must be rejected, not injected.
            config.write_text(base + "label_color#status-id=31mBAD\n",
                              encoding="utf-8")
            invalid = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(invalid.returncode, 0, invalid.stderr)
            self.assertIn(b"invalid label_color override", invalid.stderr)
            self.assertIn(b"\x1b[1;34mStatus", invalid.stdout)
            self.assertNotIn(b"31mBAD", invalid.stdout)


    def test_scoped_boxes_styles_and_blank_line_spacing(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-box-test-") as directory:
            home = Path(directory)
            config_dir = home / ".config" / "feh3D"
            config_dir.mkdir(parents=True)
            (config_dir / "logo.txt").write_text("@@@\n", encoding="utf-8")
            (config_dir / "config").write_text(
                "show_title=0\n"
                "os#primary\n"
                "custom_Status#state=Ready\n"
                "custom_Next#next=Fine\n"
                "---#hardware\n"
                "cpu\n"
                "gpu\n"
                "box#primary=1\n"
                "box_style#primary=double\n"
                "box_Status=1\n"
                "box_style_Status=solid\n"
                "box_style#state=dotted\n"
                "box#next=1\n"
                "box_style#next=dashed\n"
                "box_group#hardware=1\n"
                "box_style_group#hardware=double\n"
                "box_spacing=2\n",
                encoding="utf-8"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            visible = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", result.stdout)
            decoded = visible.decode("utf-8", "replace")
            self.assertIn("╔", decoded)   # double field/group boxes
            self.assertIn("┄", decoded)   # dotted per-ID style overrides the label
            self.assertIn("╌", decoded)   # dashed per-ID field box
            self.assertIn("Status: Ready", decoded)
            self.assertIn("Next: Fine", decoded)
            self.assertRegex(decoded, r"\n[ \t]*\n[ \t]*\n")  # spacing rows may be padded
            self.assertIn("CPU:", decoded)
            # Headless CI environments may have no GPU metadata to display.


    def test_standalone_text_with_ids_and_boxes(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-text-test-") as directory:
            home = Path(directory)
            conf = home / ".config" / "feh3D"
            conf.mkdir(parents=True)
            (conf / "logo.txt").write_text("@@@\n", encoding="utf-8")
            (conf / "config").write_text(
                "show_title=0\n"
                "text=Welcome to feh3D!\n"
                "text#notice=Just plain text, not a label: value\n"
                "text#banner=Line with = equals sign\n"
                "custom_Status#state=Running\n"
                "box#notice=1\n"
                "box_style#notice=double\n"
                "box#banner=1\n"
                "box_style#banner=dotted\n"
                "box_spacing=1\n",
                encoding="utf-8"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            rendered = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", result.stdout).decode("utf-8", "replace")
            self.assertIn("Welcome to feh3D!", rendered)
            self.assertIn("Just plain text, not a label: value", rendered)
            self.assertIn("Line with = equals sign", rendered)
            self.assertIn("Status: Running", rendered)
            self.assertIn("╔", rendered)
            self.assertIn("┄", rendered)
            self.assertNotIn("text: Welcome", rendered)
            self.assertNotIn("banner:", rendered)

    def test_standalone_text_sanitizes_terminal_controls(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-text-safe-") as directory:
            home = Path(directory)
            conf = home / ".config" / "feh3D"
            conf.mkdir(parents=True)
            (conf / "logo.txt").write_text("@@@\n", encoding="utf-8")
            (conf / "config").write_bytes(
                b"show_title=0\ntext#safe=Before"
                + b"\x1b]52;c;YXVkaXQ=\x07"
                + b"After\n"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"Before", result.stdout)
            self.assertIn(b"After", result.stdout)
            self.assertNotIn(b"\x1b]52", result.stdout)

    def test_standalone_text_colors_and_id_compatibility(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-text-color-") as directory:
            home = Path(directory)
            conf = home / ".config" / "feh3D"
            conf.mkdir(parents=True)
            (conf / "logo.txt").write_text("@@@\n", encoding="utf-8")
            config = conf / "config"
            base = (
                "show_title=0\n"
                "text=Ordinary uncolored?\n"
                "text#heading=This is the heading\n"
                "text#notice=Important information\n"
                "custom_Status#status=Online\n"
                "label_color#status=cyan\n"
                "text_color=green\n"
                "text_color#heading=red\n"
                "text_color#notice=38;5;123\n"
                "box#heading=1\n"
                "box_style#heading=double\n"
                "box#notice=1\n"
            )
            config.write_text(base, encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b[1;32mOrdinary uncolored?\x1b[0m", result.stdout)
            self.assertIn(b"\x1b[1;31mThis is the heading\x1b[0m", result.stdout)
            self.assertIn(b"\x1b[1;38;5;123mImportant information\x1b[0m", result.stdout)
            self.assertIn(b"\x1b[1;36mStatus", result.stdout)
            self.assertIn("╔", result.stdout.decode("utf-8", "replace"))
            # Invalid colors cannot replace valid prior ID settings.
            config.write_text(base + "text_color#heading=31mBAD\n", encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"invalid text_color override", result.stderr)
            self.assertIn(b"\x1b[1;31mThis is the heading\x1b[0m", result.stdout)
            self.assertNotIn(b"31mBAD", result.stdout)
            # Default stays uncolored when text_color is not configured.
            config.write_text("show_title=0\ntext#plain=Plain line\n", encoding="utf-8")
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"Plain line", result.stdout)
            self.assertNotIn(b"\x1b[1;32mPlain line", result.stdout)

    def test_multiple_ids_apply_to_colors_boxes_and_groups(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-multi-ids-") as directory:
            home = Path(directory)
            conf = home / ".config" / "feh3D"
            conf.mkdir(parents=True)
            (conf / "logo.txt").write_text("@@@\n", encoding="utf-8")
            (conf / "config").write_text(
                "show_title=0\n"
                "os#system,os-main\n"
                "text#heading,notice=Hello aliases\n"
                "custom_Status#status,health=Online\n"
                "---#hardware,components\n"
                "cpu#processor,compute\n"
                "gpu\n"
                "label_color#os-main=red\n"
                "label_color#health=green\n"
                "text_color#notice=cyan\n"
                "custom_colon#status=0\n"
                "box#system=1\n"
                "box_style#os-main=double\n"
                "box#heading=1\n"
                "box_style#notice=dotted\n"
                "box_group#components=1\n"
                "box_style_group#hardware=double\n"
                "group_separator#components=═\n",
                encoding="utf-8"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b[1;31mOS", result.stdout)
            self.assertIn(b"\x1b[1;32mStatus", result.stdout)
            self.assertIn(b"\x1b[1;36mHello aliases", result.stdout)
            output = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", result.stdout).decode("utf-8", "replace")
            self.assertIn("Status Online", output)
            self.assertIn("╔", output)
            self.assertIn("┄", output)
            self.assertIn("CPU:", output)
            # The GPU field is optional on headless/macOS CI runners.
            self.assertNotIn("status:", output)

    def test_multiple_ids_are_exact_not_substring_matches(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-exact-ids-") as directory:
            home = Path(directory)
            conf = home / ".config" / "feh3D"
            conf.mkdir(parents=True)
            (conf / "logo.txt").write_text("@@@\n", encoding="utf-8")
            (conf / "config").write_text(
                "show_title=0\n"
                "text#banner,header=Hello world\n"
                "text_color=green\n"
                "text_color#head=red\n"
                "box#head=1\n",
                encoding="utf-8"
            )
            result = self.run_fetch(["--frames", "1"], home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b[1;32mHello world", result.stdout)
            self.assertNotIn(b"\x1b[1;31mHello world", result.stdout)
            self.assertNotIn("╔", result.stdout.decode("utf-8", "replace"))


    def test_image_transport_preserves_aspect_and_does_not_clear_placement(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-image-layout-") as directory:
            image_path = Path(directory) / "logo.png"
            width = height = 8
            raw = b"".join(
                b"\x00" + b"\xff\x20\x40\xff" * width for _ in range(height))
            def chunk(name, data):
                return (struct.pack(">I", len(data)) + name + data +
                        struct.pack(">I", zlib.crc32(name + data) & 0xffffffff))
            image_path.write_bytes(
                b"\x89PNG\r\n\x1a\n" +
                chunk(b"IHDR", struct.pack(">IIBBBBB", width, height,
                                            8, 6, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
            result = self.run_fetch(
                ["--logo-mode", "image", "--logo-file", str(image_path),
                 "--graphics", "iterm2", "--frames", "2", "--no-info"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count(b"\x1b]1337;File="), 2)
            self.assertIn(b"preserveAspectRatio=1", result.stdout)
            self.assertNotIn(b"preserveAspectRatio=0", result.stdout)
            # The image area must not be wiped before each replacement.
            self.assertNotIn(b"\x1b[K", result.stdout)
            frames = re.findall(
                rb"\x1b]1337;File=[^\x07:]+:([A-Za-z0-9+/=]+)\x07",
                result.stdout)
            self.assertEqual(len(frames), 2)
            png = base64.b64decode(frames[0], validate=True)
            width_px, height_px = struct.unpack(">II", png[16:24])
            self.assertEqual(width_px % 8, 0)
            self.assertEqual(height_px % 16, 0)
            self.assertGreater(width_px, 0)
            self.assertGreater(height_px, 0)
            # Frames differ because the actual slab rotates in 3D.
            self.assertNotEqual(frames[0], frames[1])

    def test_png_graphics_modes_and_cpu_renderer(self):
        def chunk(name, payload):
            return (struct.pack(">I", len(payload)) + name + payload
                    + struct.pack(">I", zlib.crc32(name + payload) & 0xffffffff))

        def create_png(path):
            # A genuine red and green RGB logo with a transparent hole.
            w, h = 12, 12
            raw = bytearray()
            for y in range(h):
                raw.append(0)
                for x in range(w):
                    if x in (0, w-1) or y in (0, h-1) or (4 <= x <= 7 and 4 <= y <= 7):
                        raw.extend((0, 0, 0, 0))
                    elif x < w//2:
                        raw.extend((255, 20, 30, 255))
                    else:
                        raw.extend((20, 240, 50, 255))
            data = (b"\x89PNG\r\n\x1a\n" +
                    chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
                    chunk(b"IDAT", zlib.compress(raw)) +
                    chunk(b"IEND", b""))
            path.write_bytes(data)

        def check_png(payload):
            self.assertTrue(payload.startswith(b"\x89PNG\r\n\x1a\n"))
            w, h = struct.unpack(">II", payload[16:24])
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)
            self.assertLessEqual(w, 1024)
            self.assertLessEqual(h, 1024)
            self.assertEqual(payload[25], 6)
            chunks = []
            at = 8
            while at + 12 <= len(payload):
                size = struct.unpack(">I", payload[at:at+4])[0]
                kind = payload[at+4:at+8]
                data = payload[at+8:at+8+size]
                self.assertEqual(len(data), size)
                crc = struct.unpack(">I", payload[at+8+size:at+12+size])[0]
                self.assertEqual(zlib.crc32(kind+data) & 0xffffffff, crc)
                if kind == b"IDAT":
                    chunks.append(data)
                at += 12 + size
                if kind == b"IEND":
                    break
            rgba_rows = zlib.decompress(b"".join(chunks))
            self.assertEqual(len(rgba_rows), h * (1 + w*4))
            self.assertTrue(any(rgba_rows[y*(1+w*4)+1+4*x+3]
                                for y in range(h) for x in range(w)))
            # Red and green must originate from input texture, not distro ASCII colors.
            self.assertTrue(any(rgba_rows[y*(1+w*4)+1+4*x] > 180 and
                                rgba_rows[y*(1+w*4)+1+4*x+1] < 100
                                for y in range(h) for x in range(w)))
            self.assertTrue(any(rgba_rows[y*(1+w*4)+1+4*x+1] > 180
                                for y in range(h) for x in range(w)))
            return rgba_rows

        with tempfile.TemporaryDirectory(prefix="feh3d-png-logo-") as directory:
            png = Path(directory) / "custom.png"
            create_png(png)
            frames = {}
            for logo_mode in ("image", "extrude"):
                for protocol in ("kitty", "iterm2"):
                    with self.subTest(logo_mode=logo_mode, protocol=protocol):
                        args = ["--graphics", protocol, "--logo-mode", logo_mode,
                                "--logo-file", str(png), "--logo-thickness", "0.8",
                                "--renderer", "cpu", "--frames", "1", "--no-info"]
                        result = self.run_fetch(args)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        if protocol == "iterm2":
                            match = re.search(
                                rb"\x1b]1337;File=[^\x07:]+:([A-Za-z0-9+/=]+)\x07",
                                result.stdout)
                            self.assertIsNotNone(match)
                            encoded = match.group(1)
                        else:
                            parts = re.findall(
                                rb"\x1b_G([^;]*);([A-Za-z0-9+/=]+)\x1b\\",
                                result.stdout)
                            self.assertTrue(parts)
                            self.assertIn(b"a=T", parts[0][0])
                            self.assertIn(b"f=100", parts[0][0])
                            encoded = b"".join(p[1] for p in parts)
                        data = base64.b64decode(encoded, validate=True)
                        frames[(logo_mode, protocol)] = check_png(data)
            self.assertNotEqual(frames[("image", "kitty")],
                                frames[("extrude", "kitty")])

            # The ASCII mode never sends a PNG, even if graphics is requested.
            ascii_result = self.run_fetch(
                ["--graphics", "kitty", "--logo-mode", "ascii",
                 "--frames", "1", "--no-info"])
            self.assertEqual(ascii_result.returncode, 0, ascii_result.stderr)
            self.assertNotIn(b"\x1b_G", ascii_result.stdout)

            # Auto graphics must degrade to ASCII when output is a pipe.
            auto = self.run_fetch(
                ["--graphics", "auto", "--logo-mode", "image",
                 "--logo-file", str(png), "--frames", "1", "--no-info"],
                env_overrides={"TERM_PROGRAM": "iTerm.app", "KITTY_WINDOW_ID": "99"})
            self.assertEqual(auto.returncode, 0, auto.stderr)
            self.assertNotIn(b"\x1b]1337;File=", auto.stdout)
            self.assertNotIn(b"\x1b_G", auto.stdout)

            missing = self.run_fetch(
                ["--graphics", "kitty", "--logo-mode", "image",
                 "--logo-file", str(png) + "-missing", "--frames", "1"])
            self.assertNotEqual(missing.returncode, 0)
            for backend in ("gpu", "hybrid"):
                result = self.run_fetch(["--renderer", backend, "--frames", "1"])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"not implemented", result.stderr)


    def test_optional_image_decoders_are_invoked_without_shell(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-formats-") as directory:
            root = Path(directory)
            bindir = root / "bin"
            bindir.mkdir()
            # The mock decoder stands in for ImageMagick's optional format
            # delegates: the project itself need not link to every codec.
            script = bindir / "magick"
            script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys,struct,zlib\n"
                "assert sys.argv[1].endswith('odd name;literal.svg')\n"
                "assert sys.argv[-1]=='PNG32:-'\n"
                "def ch(n,d):\n"
                " return struct.pack('>I',len(d))+n+d+struct.pack('>I',zlib.crc32(n+d)&0xffffffff)\n"
                "rows=b''.join(b'\\x00'+b'\\xc8\\x14\\x1e\\xff'*16 for _ in range(16))\n"
                "sys.stdout.buffer.write(b'\\x89PNG\\r\\n\\x1a\\n'+"
                "ch(b'IHDR',struct.pack('>IIBBBBB',16,16,8,6,0,0,0))"
                "+ch(b'IDAT',zlib.compress(rows))+ch(b'IEND',b''))\n",
                encoding="utf-8")
            script.chmod(0o755)
            svg = root / "odd name;literal.svg"
            svg.write_text("<svg xmlns='http://www.w3.org/2000/svg'></svg>",
                           encoding="utf-8")
            result = self.run_fetch(
                ["--logo-mode", "image", "--logo-file", str(svg),
                 "--graphics", "iterm2", "--frames", "1", "--no-info"],
                env_overrides={"PATH": str(bindir)+":"+os.environ.get("PATH","")})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\x1b]1337;File=", result.stdout)

    def test_experimental_video_plays_frames_while_rotating(self):
        with tempfile.TemporaryDirectory(prefix="feh3d-video-") as directory:
            root = Path(directory)
            bindir = root / "bin"
            bindir.mkdir()
            mock = bindir / "ffmpeg"
            mock.write_text(
                "#!/usr/bin/env python3\n"
                "import os,sys\n"
                "assert '-stream_loop' in sys.argv\n"
                "assert '-vf' in sys.argv\n"
                "assert '-an' in sys.argv\n"
                "assert '-sn' in sys.argv\n"
                "assert 'rawvideo' in sys.argv\n"
                "assert sys.argv[sys.argv.index('-i')+1].endswith('clip test.mp4')\n"
                "width=height=128\n"
                "for red in (255,20):\n"
                " frame=bytes([red,255-red,40,255])*(width*height)\n"
                " sys.stdout.buffer.write(frame)\n"
                " sys.stdout.buffer.flush()\n",
                encoding="utf-8")
            mock.chmod(0o755)
            clip = root / "clip test.mp4"
            clip.write_bytes(b"not real media: mock exercises frame transport")
            env = {"PATH": str(bindir)+":"+os.environ.get("PATH","")}
            args=["--logo-mode","video","--video-file",str(clip),
                  "--video-fps","5","--video-shape","image",
                  "--graphics","iterm2","--frames","2","--no-info"]
            result=self.run_fetch(args,env_overrides=env)
            self.assertEqual(result.returncode,0,result.stderr)
            frames=re.findall(
                rb"\x1b]1337;File=[^\x07:]+:([A-Za-z0-9+/=]+)\x07",
                result.stdout)
            self.assertEqual(len(frames),2,result.stderr)
            self.assertNotEqual(frames[0],frames[1])
            for encoded in frames:
                self.assertTrue(base64.b64decode(encoded).startswith(
                    b"\x89PNG\r\n\x1a\n"))
            missing = self.run_fetch(
                ["--logo-mode","video","--video-file",str(root/"no.mp4"),
                 "--graphics","iterm2","--frames","1"],
                env_overrides=env)
            self.assertNotEqual(missing.returncode,0)


if __name__ == "__main__":
    unittest.main()
