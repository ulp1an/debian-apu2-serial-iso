#!/usr/bin/env python3
"""APU2 benzeri (BIOS, VGA yok, seri konsol) QEMU testi: qemu.py ISO

Önyükleme menüsü ve kurulumun ilk ekranı seri portta mı? Kurulum yapmaz.
"""
import os, re, select, subprocess, sys, time

ANSI = re.compile(rb"\x1b[\[\(][0-9;?]*[A-Za-z]?")
iso = sys.argv[1]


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


vm = VM("-drive", f"if=none,id=stick,format=raw,file={iso},readonly=on",
        "-device", "usb-storage,drive=stick,bootindex=1")
vm.expect(rb"seri konsol[\s\S]*boot:", 120)
vm.send("install\r")
vm.expect(rb"Select a language|Choose language", 600)
vm.p.kill()
print("\nBASARILI")
