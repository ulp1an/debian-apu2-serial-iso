#!/usr/bin/env bash
# Resmi Debian amd64 netinst ISO'sunu seri konsoldan kurulacak hale getirir.
#
#   ./build.sh                     en güncel kararlı sürümü indir, doğrula, yamala
#   ./build.sh debian-13...iso     eldeki ISO'yu yamala (imzayı kendin doğrula)
#
# Ortam değişkenleri: BAUD (115200), TIMEOUT saniye (15), OUTDIR (out)
set -euo pipefail

BAUD=${BAUD:-115200}
TIMEOUT=${TIMEOUT:-15}
OUTDIR=${OUTDIR:-out}
BASE=https://cdimage.debian.org/debian-cd/current/amd64/iso-cd
# https://www.debian.org/CD/verify - "Debian CD signing key"
SIGNING_KEY=DF9B9C49EAA9298432589D76DA87E80D6294BE9B

die() { echo "HATA: $*" >&2; exit 1; }
[[ $BAUD =~ ^[0-9]+$ && $TIMEOUT =~ ^[0-9]+$ ]] || die "BAUD ve TIMEOUT sayı olmalı"
for c in xorriso md5sum sha512sum; do
    command -v "$c" >/dev/null || die "$c gerekli (apt install xorriso)"
done

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$OUTDIR"

download() {
    local keyring="" k
    for c in curl gpg gpgv; do command -v "$c" >/dev/null || die "$c gerekli"; done
    for k in /usr/share/keyrings/debian-role-keys.{pgp,gpg}; do
        [[ -f $k ]] && { keyring=$k; break; }
    done
    [[ -n $keyring ]] || die "debian-keyring paketi gerekli (apt install debian-keyring)"

    curl -fsSL --retry 3 -o "$work/SHA512SUMS" "$BASE/SHA512SUMS"
    curl -fsSL --retry 3 -o "$work/SHA512SUMS.sign" "$BASE/SHA512SUMS.sign"

    # Yalnızca sabitlenmiş anahtarı kabul et.
    mkdir -m 700 "$work/gnupg"
    gpg --homedir "$work/gnupg" --quiet --no-default-keyring --keyring "$keyring" \
        --export "$SIGNING_KEY" > "$work/key.gpg"
    [[ -s $work/key.gpg ]] || die "imza anahtarı $keyring içinde yok"
    gpgv --keyring "$work/key.gpg" "$work/SHA512SUMS.sign" "$work/SHA512SUMS" \
        || die "SHA512SUMS imzası geçersiz"

    local name
    name=$(awk '$2 ~ /^debian-[0-9.]+-amd64-netinst\.iso$/ {print $2}' "$work/SHA512SUMS")
    [[ -n $name && $name != *$'\n'* ]] || die "netinst ISO adı bulunamadı"
    src=$OUTDIR/$name
    [[ -f $src ]] || {
        curl -fL --retry 3 -o "$src.part" "$BASE/$name"
        mv "$src.part" "$src"
    }
    grep -F "  $name" "$work/SHA512SUMS" | (cd "$OUTDIR" && sha512sum -c --strict -) \
        || die "ISO özeti tutmuyor: $src"
}

if [[ $# -gt 0 ]]; then
    src=$1
    [[ -f $src ]] || die "dosya yok: $src"
else
    download
fi

name=$(basename "$src" .iso)
dst=$OUTDIR/$name-serial.iso

extract() { xorriso -osirrox on -indev "$src" -extract "$1" "$2" >/dev/null 2>&1; }
extract /isolinux/isolinux.cfg "$work/orig.cfg" || die "isolinux.cfg yok: BIOS destekli Debian ISO'su değil"
extract /md5sum.txt "$work/md5sum.txt" || die "md5sum.txt yok"
extract /install.amd/vmlinuz "$work/vmlinuz" || die "/install.amd/vmlinuz yok: amd64 kurulum ISO'su değil"
chmod u+w "$work"/*

# '---' sonrasındaki parametreleri debian-installer kurulan sisteme de taşır.
con="console=ttyS0,${BAUD}n8"
cat > "$work/isolinux.cfg" <<CFG
# debian-apu2-serial-iso: menü seri portta, VGA kapalı
serial 0 $BAUD
console 0
path
display serial.txt
prompt 1
timeout $((TIMEOUT * 10))
default install

label install
  kernel /install.amd/vmlinuz
  append initrd=/install.amd/initrd.gz vga=off --- $con

label expert
  kernel /install.amd/vmlinuz
  append priority=low initrd=/install.amd/initrd.gz vga=off --- $con

label rescue
  kernel /install.amd/vmlinuz
  append rescue/enable=true initrd=/install.amd/initrd.gz vga=off --- $con
CFG
cat > "$work/serial.txt" <<TXT

  $name - seri konsol ($BAUD 8N1)

  install   Normal kurulum (varsayilan)
  expert    Uzman kurulumu
  rescue    Kurtarma modu

  Secenegi yazip Enter'a bas. $TIMEOUT sn sonra 'install' baslar.

TXT

# ISO'nun kendi bütünlük listesini güncelle.
{
    grep -vE ' \./isolinux/(isolinux\.cfg|serial\.txt)$' "$work/md5sum.txt"
    for f in isolinux.cfg serial.txt; do
        echo "$(md5sum < "$work/$f" | cut -d' ' -f1)  ./isolinux/$f"
    done
} > "$work/md5sum.new"

rm -f "$dst"
# 'replay' özgün El Torito + isohybrid önyükleme kayıtlarını korur (dd ile USB'ye yazılabilir).
xorriso -indev "$src" -outdev "$dst" -boot_image any replay \
    -map "$work/isolinux.cfg" /isolinux/isolinux.cfg \
    -map "$work/serial.txt" /isolinux/serial.txt \
    -map "$work/md5sum.new" /md5sum.txt \
    -chmod 0444 /isolinux/isolinux.cfg /isolinux/serial.txt /md5sum.txt --

(cd "$OUTDIR" && sha256sum "$name-serial.iso" > "$name-serial.iso.sha256")
echo "Hazır: $dst"
