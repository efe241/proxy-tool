# 🛡️ Proxy Tool

Gelişmiş, çok iş parçacıklı (multi-threaded) ve iki farklı arayüz seçeneği sunan (Web Dashboard & Terminal TUI) gelişmiş bir **Proxy Scraper & Checker** uygulaması.

Uygulama, internetteki en popüler public kaynaklardan (40+ kaynak) proxy'leri çeker, bunları tiplerine göre (HTTP, SOCKS4, SOCKS5) ayırır, hızlarını ve coğrafi konumlarını doğrular ve kaydeder.

---

## ✨ Öne Çıkan Özellikler

1. **Çift Arayüz Desteği**:
   * **Web Dashboard**: Gerçek zamanlı grafikler, tablolar, filtreleme/arama ve log konsolu sunan modern, karanlık tema (glassmorphic) web paneli.
   * **Terminal TUI**: Terminal üzerinden çalışan, canlı spinner ve parlayan renk animasyonları barındıran zengin metin arayüzü.
2. **Hızlı Filtreleme (TCP Handshake)**: Ölü proxy'leri tespit etmek için önce hızlı bir TCP bağlantısı kurarak %90'ın üzerindeki çalışmayan proxy'leri saniyeler içinde eler.
3. **Güvenli Google 204 Doğrulaması**: Proxy bağlantısını test etmek için Google'ın `generate_204` servisini kullanarak sahte (yönlendirme yapan) proxy'leri eler.
4. **GeoIP & ISP Analizi**: Çalışan proxy'lerin hangi ülkede/şehirde olduğunu ve hangi servis sağlayıcıyı (ISP) kullandığını tespit eder.
5. **Otomatik Çıktı Üretimi**: Aktif proxy'leri hem detaylı bir `proxies.json` dosyasında hem de sadece IP:Port içeren temiz listeler halinde (`http.txt`, `socks4.txt`, `socks5.txt`) kaydeder.

---

## 🛠️ Kurulum

Gerekli Python kütüphanelerini yükleyin:

```bash
pip install Flask requests PySocks beautifulsoup4 lxml rich
```

---

## 🚀 Çalıştırma

### 🌐 1. Web Dashboard (Arayüz) Modu

Web sunucusunu başlatın:

```bash
python app.py
```

Ardından tarayıcınızdan **[http://127.0.0.1:5000](http://127.0.0.1:5000)** adresine gidin ve **Başlat** butonuna tıklayın.

### 🖥️ 2. Terminal TUI Modu

Terminal arayüzünü doğrudan başlatın:

```bash
python tui.py
```

Açılan ekran üzerinden eşzamanlı thread sayısını ve zaman aşımı (timeout) değerini girerek doğrulamayı başlatabilirsiniz.

---

## 📂 Çıktı Yapısı

Çalışma sonrasında dizinde şu dosyalar üretilir:
* `proxies.json`: Detaylı JSON veri yapısı.
* `http.txt`: Sadece aktif HTTP/HTTPS proxy'leri.
* `socks4.txt`: Sadece aktif SOCKS4 proxy'leri.
* `socks5.txt`: Sadece aktif SOCKS5 proxy'leri.

---

## ⚖️ Lisans

Bu proje eğitim ve kişisel kullanım amacıyla geliştirilmiştir. Yasal sorumluluk tamamen kullanıcıya aittir.
