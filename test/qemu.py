#!/usr/bin/env python3
"""APU2 benzeri (BIOS, VGA yok, seri konsol, USB disk) QEMU testi.

qemu.py menu ISO     önyükleme menüsü ve kurulumun ilk ekranı seri portta mı?
qemu.py full ISO     USB diske tam kurulum yap, diskten seri konsola açıl
"""
import functools, http.server, os, re, select, subprocess, sys, threading, time

ANSI = re.compile(rb"\x1b[\[\(][0-9;?]*[A-Za-z]?")
mode, iso = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))


class VM:
    def __init__(self, *extra):
        cmd = ["qemu-system-x86_64", "-m", "2048", "-smp", "2", "-nographic", "-vga", "none",
               "-monitor", "none", "-serial", "stdio", "-no-reboot", "-device", "qemu-xhci",
               "-netdev", "user,id=n", "-device", "igb,netdev=n"]
        if os.access("/dev/kvm", os.W_OK):
            cmd += ["-enable-kvm", "-cpu", "host"]
        self.p = subprocess.Popen(cmd + list(extra), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.buf = b""

    def pump(self, t=1):
        if select.select([self.p.stdout], [], [], t)[0]:
            d = os.read(self.p.stdout.fileno(), 65536)
            self.buf += d
            sys.stdout.buffer.write(d)
            sys.stdout.flush()
            return bool(d)
        return True

    def expect(self, pat, timeout):
        end = time.time() + timeout
        while time.time() < end:
            m = re.search(pat, ANSI.sub(b"", self.buf))
            if m:
                self.buf = b""
                return
            if not self.pump():
                break
        self.p.kill()
        sys.exit(f"\nBASARISIZ: {pat!r} gorulmedi")

    def send(self, s):
        for c in s.encode():
            self.p.stdin.write(bytes([c]))
            self.p.stdin.flush()
            time.sleep(0.05)

    def wait_off(self, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if self.p.poll() is not None or not self.pump():
                self.p.wait()
                return
        self.p.kill()
        sys.exit("\nBASARISIZ: kurulum zamaninda bitmedi")


def usb(path, name, idx, ro=False):
    return ["-drive", f"if=none,id={name},format=raw,file={path}" + (",readonly=on" if ro else ""),
            "-device", f"usb-storage,drive={name},bootindex={idx}"]


vm = VM(*usb(iso, "stick", 1, True), *(usb("test-disk.img", "ssd", 2) if mode == "full" and
        not subprocess.check_call(["truncate", "-s", "12G", "test-disk.img"]) else []))
vm.expect(rb"seri konsol[\s\S]*boot:", 120)
if mode == "menu":
    vm.send("install\r")
    vm.expect(rb"Select a language|Choose language", 600)
    vm.p.kill()
else:
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=here)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    vm.send("install auto=true priority=critical url=http://10.0.2.2:8000/preseed.cfg\r")
    vm.wait_off(45 * 60)
    print("\n=== Kurulan sistem yalnizca USB diskten aciliyor ===")
    vm = VM(*usb("test-disk.img", "ssd", 1))
    vm.expect(rb"GNU GRUB", 120)
    vm.expect(rb"aputest login:", 300)
    vm.send("root\r")
    vm.expect(rb"Password:", 30)
    vm.send("test\r")
    vm.expect(rb"root@aputest", 60)
    vm.send("cat /proc/cmdline\r")
    vm.expect(rb"BOOT_IMAGE\S+ .*console=ttyS0,115200n8", 30)
    vm.p.kill()
print("\nBASARILI")
