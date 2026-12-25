# SPDX-License-Identifier: MIT
"""Poster peta lapangan golf untuk kartu skor KORBANDRAIN.

Semua piksel dilukis sendiri di atas bytearray RGB, lalu dibungkus
menjadi PNG memakai zlib/struct dari pustaka standar saja.  Tidak ada
berkas gambar, font, atau paket pihak ketiga yang ikut campur: huruf
baloknya pun digambar dari pola titik kecil di bawah ini.
"""

import math
import os
import struct
import zlib
from pathlib import Path

LEBAR = 1024
TINGGI = 1024

# --- palet: warna poster yang sengaja jenuh dan berani -------------------
LAGUNA = (0, 176, 196)        # langit turquoise di bagian atas
LAGUNA_MUDA = (96, 226, 214)  # langit yang memudar ke cakrawala
LIME = (132, 211, 62)         # bukit belakang
RUMPUT = (58, 178, 76)        # tanah depan
RUMPUT_GELAP = (34, 138, 62)  # bayangan dan semak
KREM = (248, 233, 178)        # fairway
KREM_TEPI = (226, 199, 128)   # pinggiran fairway
PUTIH = (255, 255, 252)
NAVY = (13, 34, 84)
MERAH_MUDA = (255, 138, 158)
API = (255, 112, 28)
API_MUDA = (255, 196, 40)
KAYU = (122, 78, 40)

# Sepuluh hole, urut mengikuti fairway yang berkelok seperti ular:
# baris atas berjalan kiri-ke-kanan, baris bawah pulang kanan-ke-kiri.
# (nomor hole, bytes, x, y, warna bendera, warna angka di bendera)
HOLE = [
    (1, 42, 118, 415, (226, 38, 54), PUTIH),
    (2, 37, 315, 415, (124, 58, 196), PUTIH),
    (3, 58, 512, 415, (24, 92, 214), PUTIH),
    (4, 29, 709, 415, (214, 36, 140), PUTIH),
    (5, 64, 906, 415, (0, 140, 140), PUTIH),
    (6, 45, 906, 725, (238, 118, 16), PUTIH),
    (7, 51, 709, 725, (22, 146, 74), PUTIH),
    (8, 33, 512, 725, (188, 24, 44), PUTIH),
    (9, 71, 315, 725, (62, 52, 178), PUTIH),
    (10, 48, 118, 725, (150, 84, 20), PUTIH),
]
TOTAL_BYTES = 478

# Huruf balok 5x7.  Setiap baris adalah lima piksel pola; skala
# memperbesar tiap piksel pola menjadi kotak padat, jadi angka tetap
# terbaca dari jauh tanpa perlu berkas font.
POLA_HURUF = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


class KertasPoster:
    """Kanvas RGB mentah dengan kuas-kuas bentuk sederhana."""

    def __init__(self, lebar, tinggi):
        self.lebar = lebar
        self.tinggi = tinggi
        self.piksel = bytearray(lebar * tinggi * 3)

    def titik(self, x, y, warna):
        if 0 <= x < self.lebar and 0 <= y < self.tinggi:
            awal = (y * self.lebar + x) * 3
            self.piksel[awal:awal + 3] = bytes(warna)

    def rentang_baris(self, y, x1, x2, warna):
        """Isi satu potongan baris mendatar sekaligus (cepat, tanpa loop titik)."""
        if y < 0 or y >= self.tinggi:
            return
        x1 = max(0, x1)
        x2 = min(self.lebar - 1, x2)
        if x2 < x1:
            return
        awal = (y * self.lebar + x1) * 3
        self.piksel[awal:awal + (x2 - x1 + 1) * 3] = bytes(warna) * (x2 - x1 + 1)

    def tuang_semua(self, warna):
        self.piksel[:] = bytes(warna) * (self.lebar * self.tinggi)

    def elips(self, cx, cy, rx, ry, warna):
        for y in range(cy - ry, cy + ry + 1):
            sisa = 1.0 - ((y - cy) / ry) ** 2
            if sisa < 0:
                continue
            bentang = int(rx * math.sqrt(sisa))
            self.rentang_baris(y, cx - bentang, cx + bentang, warna)

    def cakram(self, cx, cy, jari, warna):
        self.elips(cx, cy, jari, jari, warna)

    def gelang(self, cx, cy, jari_luar, tebal, warna):
        """Cincin: cakram warna, lalu lubangnya tidak disentuh di sini --
        pemanggil menimpa bagian dalam dengan warna berikutnya."""
        self.cakram(cx, cy, jari_luar, warna)
        return jari_luar - tebal

    def kotak(self, x1, y1, x2, y2, warna):
        for y in range(y1, y2 + 1):
            self.rentang_baris(y, x1, x2, warna)

    def kotak_bulat(self, x1, y1, x2, y2, lengkung, warna):
        for y in range(y1, y2 + 1):
            if y < y1 + lengkung:
                dy = y1 + lengkung - y
            elif y > y2 - lengkung:
                dy = y - (y2 - lengkung)
            else:
                dy = 0
            geser = 0
            if dy:
                geser = lengkung - int(math.sqrt(max(0, lengkung ** 2 - dy ** 2)))
            self.rentang_baris(y, x1 + geser, x2 - geser, warna)

    def poligon(self, sudut, warna):
        """Isi poligon dengan uji sinar-menyilang per piksel di kotak batasnya."""
        xs = [s[0] for s in sudut]
        ys = [s[1] for s in sudut]
        for y in range(min(ys), max(ys) + 1):
            for x in range(min(xs), max(xs) + 1):
                di_dalam = False
                j = len(sudut) - 1
                for i in range(len(sudut)):
                    xi, yi = sudut[i]
                    xj, yj = sudut[j]
                    if (yi > y) != (yj > y):
                        x_silang = xi + (y - yi) * (xj - xi) / (yj - yi)
                        if x < x_silang:
                            di_dalam = not di_dalam
                    j = i
                if di_dalam:
                    self.titik(x, y, warna)

    def sapuan(self, x1, y1, x2, y2, tebal, warna):
        """Garis tebal berujung bulat: cap jari-jari kecil di sepanjang lintasan."""
        jarak = math.hypot(x2 - x1, y2 - y1)
        langkah = max(1, int(jarak))
        jari = max(1, tebal // 2)
        for i in range(langkah + 1):
            t = i / langkah
            self.cakram(round(x1 + (x2 - x1) * t),
                        round(y1 + (y2 - y1) * t), jari, warna)

    def busur(self, cx, cy, jari, sudut_awal, sudut_akhir, tebal, warna):
        langkah = 90
        for i in range(langkah + 1):
            sudut = sudut_awal + (sudut_akhir - sudut_awal) * i / langkah
            self.cakram(round(cx + jari * math.cos(sudut)),
                        round(cy + jari * math.sin(sudut)),
                        max(1, tebal // 2), warna)

    def lebar_tulisan(self, teks, skala, jarak_huruf):
        if not teks:
            return 0
        return len(teks) * 5 * skala + (len(teks) - 1) * jarak_huruf

    def tulis(self, teks, x, y, skala, warna, jarak_huruf=None):
        """Tulis teks balok; (x, y) adalah pojok kiri-atas huruf pertama."""
        if jarak_huruf is None:
            jarak_huruf = skala + 2
        kursor = x
        for huruf in teks:
            pola = POLA_HURUF[huruf]
            for baris, isi_baris in enumerate(pola):
                for kolom, sel in enumerate(isi_baris):
                    if sel == "1":
                        self.kotak(kursor + kolom * skala,
                                   y + baris * skala,
                                   kursor + (kolom + 1) * skala - 1,
                                   y + (baris + 1) * skala - 1,
                                   warna)
            kursor += 5 * skala + jarak_huruf
        return kursor - jarak_huruf - x

    def tulis_tengah(self, teks, cx, y, skala, warna, jarak_huruf=None):
        if jarak_huruf is None:
            jarak_huruf = skala + 2
        lebar = self.lebar_tulisan(teks, skala, jarak_huruf)
        self.tulis(teks, cx - lebar // 2, y, skala, warna, jarak_huruf)


def campur(warna_a, warna_b, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(warna_a, warna_b))


def lukis_langit(kertas):
    # Gradien dibuat berundak (16 pita) supaya PNG tetap ramping.
    pita = 16
    batas_bawah = 470
    for i in range(pita):
        y1 = i * batas_bawah // pita
        y2 = (i + 1) * batas_bawah // pita - 1
        kertas.kotak(0, y1, LEBAR - 1, y2, campur(LAGUNA, LAGUNA_MUDA, i / (pita - 1)))
    kertas.kotak(0, batas_bawah, LEBAR - 1, TINGGI - 1, RUMPUT)
    # Matahari pucat di kiri, awan-awan gembul yang sederhana.
    kertas.cakram(96, 238, 58, (255, 240, 150))
    kertas.cakram(96, 238, 44, (255, 226, 92))
    for cx, cy, rx in ((300, 226, 86), (548, 232, 66), (688, 262, 54)):
        kertas.elips(cx, cy, rx, 26, PUTIH)
        kertas.elips(cx - rx // 3, cy - 18, rx // 2, 24, PUTIH)
        kertas.elips(cx + rx // 3, cy - 14, rx // 2, 22, PUTIH)


def lukis_bukit_dan_fairway(kertas):
    # Dua bukit lime besar bertemu di tengah, lalu tanah depan yang rata.
    kertas.elips(-80, 600, 640, 300, LIME)
    kertas.elips(1120, 580, 660, 320, (112, 198, 58))
    kertas.elips(512, 1180, 900, 430, RUMPUT)
    # Fairway krem mengikuti urutan hole, masuk dari tepi kiri atas
    # dan keluar lagi di tepi kiri bawah.  Di antara dua cakram,
    # lintasannya menyimpang naik-turun bergantian supaya jalurnya
    # terasa berkelok, bukan pita lurus.
    titik_hole = [(x, y) for _, _, x, y, _, _ in HOLE]
    lintasan = [(0, 448)]
    for i, (x, y) in enumerate(titik_hole):
        if i:
            px, py = titik_hole[i - 1]
            if py == y:  # segmen mendatar: sisipkan lengkungan di tengah
                arah_lengkung = -46 if i % 2 else 46
                lintasan.append(((px + x) // 2, y + arah_lengkung))
            else:        # segmen menurun di kanan: lengkung ke luar
                lintasan.append((x + 34, (py + y) // 2))
        lintasan.append((x, y))
    lintasan.append((0, 692))
    for tebal, warna in ((118, KREM_TEPI), (104, KREM)):
        for (x1, y1), (x2, y2) in zip(lintasan, lintasan[1:]):
            kertas.sapuan(x1, y1, x2, y2, tebal, warna)
    # Garis potong rumput miring di tanah bawah, selang-seling dua hijau.
    for i in range(7):
        x_dasar = i * 170 - 120
        kertas.poligon([(x_dasar, TINGGI), (x_dasar + 85, TINGGI),
                        (x_dasar + 235, 828), (x_dasar + 150, 828)],
                       (66, 190, 84) if i % 2 else RUMPUT)
    # Tiga pohon payung mengisi tanah kosong di bawah baris kedua.
    for x, y, skala_pohon in ((150, 918, 1.0), (512, 938, 1.25), (874, 918, 1.0)):
        tinggi_batang = int(58 * skala_pohon)
        kertas.sapuan(x, y, x, y - tinggi_batang, int(16 * skala_pohon), KAYU)
        rimbun = int(52 * skala_pohon)
        kertas.cakram(x, y - tinggi_batang - rimbun // 2, rimbun, RUMPUT_GELAP)
        kertas.cakram(x - rimbun // 2, y - tinggi_batang - 8, rimbun * 2 // 3, (44, 158, 70))
        kertas.cakram(x + rimbun // 2, y - tinggi_batang - 8, rimbun * 2 // 3, (44, 158, 70))
        kertas.cakram(x - 14, y - tinggi_batang - rimbun // 2 - 10, 7, (255, 92, 120))
        kertas.cakram(x + 20, y - tinggi_batang - rimbun // 2 + 6, 7, API_MUDA)
    # Bintik bunga dan semak kecil di tanah kosong bagian bawah.
    for i, (x, y) in enumerate(((70, 920), (210, 960), (360, 915), (520, 965),
                                (675, 920), (820, 960), (950, 915), (455, 905),
                                (760, 900), (140, 880), (890, 875))):
        warna_bunga = ((255, 92, 120), (255, 210, 60), PUTIH, (190, 120, 255))[i % 4]
        kertas.cakram(x, y, 9, warna_bunga)
        kertas.cakram(x, y, 4, (255, 240, 170))
    for x, y in ((40, 850), (984, 850), (512, 880)):
        kertas.elips(x, y, 62, 30, RUMPUT_GELAP)
        kertas.elips(x - 30, y - 16, 36, 24, RUMPUT_GELAP)
        kertas.elips(x + 32, y - 14, 38, 24, RUMPUT_GELAP)


def lukis_bendera(kertas, nomor, x, y_cakram, warna, warna_angka):
    """Tiang pin dan bendera bernomor hole, berdiri di atas cakram bytes."""
    puncak = y_cakram - 158
    # Bendera menghadap ke tengah lapangan agar tidak keluar kanvas.
    arah = -1 if x > 800 else 1
    kertas.sapuan(x, y_cakram - 40, x, puncak, 10, NAVY)
    kertas.sapuan(x, y_cakram - 40, x, puncak, 5, PUTIH)
    kertas.cakram(x, puncak, 8, NAVY)
    ujung = x + arah * 84
    kertas.poligon([(x, puncak + 4), (ujung, puncak + 26), (x, puncak + 50)], warna)
    # Angka hole duduk di pangkal bendera, bagian yang paling lebar.
    teks = str(nomor)
    skala = 4
    lebar = kertas.lebar_tulisan(teks, skala, 4)
    if arah > 0:
        kertas.tulis(teks, x + 9, puncak + 13, skala, warna_angka, 4)
    else:
        kertas.tulis(teks, x - 9 - lebar, puncak + 13, skala, warna_angka, 4)


def lukis_cakram_bytes(kertas, nilai, x, y):
    kertas.elips(x + 9, y + 13, 82, 76, RUMPUT_GELAP)   # bayangan lembut
    dalam = kertas.gelang(x, y, 82, 7, NAVY)
    kertas.cakram(x, y, dalam, PUTIH)
    # Angka bytes besar: dua digit skala 9 (tinggi 63) di tengah cakram.
    kertas.tulis_tengah(str(nilai), x, y - 48, 9, NAVY, 10)
    kertas.tulis_tengah("BYTES", x, y + 24, 4, NAVY, 2)


def lukis_wisp(kertas):
    """Bola wisp raksasa berwajah, ekor apinya menjilat ke pojok kanan-atas."""
    cx, cy, jari = 862, 158, 92
    # Ekor api tiga lidah di belakang bola, semuanya berhenti sebelum
    # bingkai supaya tidak terlihat terpotong.
    kertas.poligon([(cx + 26, cy - 66), (1002, 34), (972, 104),
                    (cx + 70, cy - 18)], API)
    kertas.poligon([(cx + 52, cy - 40), (1006, 96), (966, 146),
                    (cx + 78, cy + 4)], API)
    kertas.poligon([(cx + 40, cy - 52), (978, 58), (952, 112),
                    (cx + 72, cy - 8)], API_MUDA)
    kertas.poligon([(cx + 58, cy - 30), (950, 84), (932, 118),
                    (cx + 70, cy + 2)], (255, 240, 170))
    # Percikan api kecil yang lepas dari ekornya.
    for px, py, pr in ((986, 176, 9), (958, 204, 7), (1002, 128, 6)):
        kertas.cakram(px, py, pr, API)
        kertas.cakram(px, py, pr // 2, API_MUDA)
    # Badan bola: gelang navy, isi putih, lesung-lesung kecil khas bola golf.
    dalam = kertas.gelang(cx, cy, jari, 7, NAVY)
    kertas.cakram(cx, cy, dalam, PUTIH)
    for dx, dy in ((-58, -46), (-24, -66), (26, -64), (60, -40),
                   (-68, 6), (70, 14), (-44, 58), (48, 60), (0, 74)):
        kertas.cakram(cx + dx, cy + dy, 7, (214, 232, 238))
    # Wajah: mata bulat, alis miring ceria, senyum lebar, pipi merona.
    kertas.cakram(cx - 34, cy - 12, 11, NAVY)
    kertas.cakram(cx + 34, cy - 12, 11, NAVY)
    kertas.cakram(cx - 30, cy - 16, 4, PUTIH)
    kertas.cakram(cx + 38, cy - 16, 4, PUTIH)
    kertas.busur(cx - 34, cy - 26, 20, math.radians(205), math.radians(335), 7, NAVY)
    kertas.busur(cx + 34, cy - 26, 20, math.radians(205), math.radians(335), 7, NAVY)
    kertas.busur(cx, cy + 6, 40, math.radians(25), math.radians(155), 9, NAVY)
    kertas.elips(cx - 58, cy + 24, 16, 10, MERAH_MUDA)
    kertas.elips(cx + 58, cy + 24, 16, 10, MERAH_MUDA)


def lukis_papan_nama(kertas):
    """Pill navy di kiri-atas: nama pemain dan total bytes."""
    kertas.kotak_bulat(34, 38, 716, 168, 62, NAVY)
    kertas.kotak_bulat(46, 50, 704, 156, 52, (20, 52, 118))
    kertas.tulis("KORBANDRAIN", 78, 62, 6, PUTIH, 8)
    kertas.tulis("TOTAL 478 BYTES", 80, 116, 4, API_MUDA, 5)
    # Ikon pin kecil di ujung kanan pill.
    kertas.sapuan(648, 132, 648, 66, 6, PUTIH)
    kertas.poligon([(648, 66), (692, 80), (648, 96)], (226, 38, 54))
    kertas.elips(648, 138, 30, 9, RUMPUT)


def lukis_poster():
    assert sum(nilai for _, nilai, *_ in HOLE) == TOTAL_BYTES, "total bytes meleset"
    kertas = KertasPoster(LEBAR, TINGGI)
    lukis_langit(kertas)
    lukis_bukit_dan_fairway(kertas)
    for nomor, nilai, x, y, warna, warna_angka in HOLE:
        lukis_bendera(kertas, nomor, x, y, warna, warna_angka)
    for nomor, nilai, x, y, warna, warna_angka in HOLE:
        lukis_cakram_bytes(kertas, nilai, x, y)
    lukis_wisp(kertas)
    lukis_papan_nama(kertas)
    # Bingkai navy tipis menutup poster seperti kartu cetak.
    for i in range(10):
        kertas.kotak(i, i, LEBAR - 1 - i, i, NAVY)
        kertas.kotak(i, TINGGI - 1 - i, LEBAR - 1 - i, TINGGI - 1 - i, NAVY)
        kertas.kotak(i, i, i, TINGGI - 1 - i, NAVY)
        kertas.kotak(LEBAR - 1 - i, i, LEBAR - 1 - i, TINGGI - 1 - i, NAVY)
    return kertas


def potongan_png(jenis, isi):
    return (struct.pack(">I", len(isi)) + jenis + isi
            + struct.pack(">I", zlib.crc32(jenis + isi) & 0xFFFFFFFF))


def bungkus_png(kertas):
    baris = []
    langkah = kertas.lebar * 3
    for y in range(kertas.tinggi):
        baris.append(b"\x00" + bytes(kertas.piksel[y * langkah:(y + 1) * langkah]))
    kepala = struct.pack(">IIBBBBB", kertas.lebar, kertas.tinggi, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + potongan_png(b"IHDR", kepala)
            + potongan_png(b"IDAT", zlib.compress(b"".join(baris), 9))
            + potongan_png(b"IEND", b""))


def tentukan_tujuan():
    dari_env = os.environ.get("OUTPUT_PATH")
    if dari_env:
        return Path(dari_env)
    return Path("/output/entry.png")


def main():
    data = bungkus_png(lukis_poster())
    tujuan = tentukan_tujuan()
    try:
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        tujuan.write_bytes(data)
    except OSError:
        tujuan = Path(__file__).resolve().with_name("entry.png")
        tujuan.write_bytes(data)
    print(f"poster {LEBAR}x{TINGGI} -> {tujuan} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
