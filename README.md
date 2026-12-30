# debian-apu2-serial-iso

Resmi Debian amd64 netinst ISO'sunu, PC Engines APU2 gibi ekran çıkışı olmayan kartlara
**seri konsoldan** (115200 8N1) kurulabilecek hale getirir. Resmi bir Debian yayını değildir.

## Kullanım

Hazır ISO **Releases** sayfasındadır. Kendin üretmek için (Debian/Ubuntu):

```sh
sudo apt install xorriso curl gpg gpgv debian-keyring
./build.sh
```

Betik güncel kararlı sürümü indirir, imzasını ve SHA512 özetini doğrular, `out/*-serial.iso`
dosyasını üretir. Farklı hız için: `BAUD=9600 ./build.sh`

USB belleğe yaz (`/dev/sdX` üzerindeki **her şey silinir**):

```sh
sudo dd if=debian-XX-amd64-netinst-serial.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

## APU2'ye kurulum

1. Seri kabloyu bağla: `screen /dev/ttyUSB0 115200`
2. Kurulum belleğini ve hedef USB SSD'yi tak, kartı aç, **F10** ile belleği seç.
3. `boot:` satırında Enter'a bas (15 saniye sonra kendiliğinden başlar).
4. Diski ve GRUB'ın kurulacağı yeri seçerken boyuta bak: hedef SSD olmalı, kurulum belleği değil.
5. Belleği çıkar, yeniden başlat.

Kurulum etkileşimlidir; ISO hiçbir diski sormadan silmez.

## Ne değişiyor?

- `isolinux.cfg`: grafik menü yerine seri port menüsü (`install`, `expert`, `rescue`)
- `serial.txt`: menü metni (yeni dosya)
- Çekirdek parametresi: `console=ttyS0,115200n8` (kurulan sisteme de aktarılır)
- `md5sum.txt`: yukarıdaki dosyalar için güncellenir

Çekirdek, kurulum programı ve paketler değişmez. UEFI menüsüne dokunulmaz; APU2 BIOS ile açılır.

## Test

GitHub Actions her derlemede ISO'yu QEMU'da (VGA yok, seri konsol, USB disk) açar, USB diske tam
kurulum yapar ve kurulan sistemin seri konsoldan oturum açtığını doğrular. `test/preseed.cfg`
yalnızca bu test içindir. Gerçek APU2 donanımında otomatik test yoktur.
