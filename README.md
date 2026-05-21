# 🏢 İzinPort - Personel İzin Yönetim Sistemi

İzinPort, şirket içindeki personellerin izin taleplerini dijitalleştirmek, İK süreçlerini otomatize etmek ve yıllık izin bakiyelerini hatasız bir şekilde yönetmek için geliştirilmiş **Python tabanlı modern bir masaüstü uygulamasıdır.**

## ✨ Öne Çıkan Özellikler

*   **Zeki Hafta Sonu Algoritması:** Personellerin talep ettiği izin tarihlerinin arasına giren **Cumartesi ve Pazar** günlerini otomatik olarak tespit eder ve bu günleri personelin izninden düşmez (Sadece resmi iş günlerini hesaplar).
*   **Otomatik Kıdem Hesaplama:** Yeni bir personel sisteme eklendiğinde "İşe Giriş Tarihi" baz alınarak otomatik kıdem hesabı yapılır. Müşteri kuralı gereği:
    *   *10 Yıla kadar hizmeti olanlar:* **20 Gün**
    *   *10 Yıl ve üzeri hizmeti olanlar:* **30 Gün** yıllık izin hakkına sahip olur.
*   **Modern ve Akıcı Arayüz:** `CustomTkinter` kullanılarak Windows standartlarına uygun, koyu/açık mod destekli (Dark Mode), akıcı kaydırma çubuklarına sahip çağdaş bir arayüz tasarlanmıştır.
*   **Çift Yönlü Güvenlik Paneli:** Yönetici (Admin) ve Personel için iki ayrı, yetkilendirilmiş modern panel mimarisi sunar.
*   **Kurulumsuz Veritabanı:** Gömülü `SQLite3` kullanıldığı için ekstra bir sunucu kurulumu gerektirmez. Tüm veriler güvenle yerel dizinde saklanır ve şifreler SHA-256 ile kriptolanır.

---

## 🛠 Kullanılan Teknolojiler

*   **Dil:** Python 3.x
*   **GUI Kütüphanesi:** CustomTkinter, Tkinter (Treeview)
*   **Veritabanı:** SQLite3
*   **Şifreleme:** Hashlib (SHA-256)

---

## ⚙️ Kurulum ve Çalıştırma

Projeyi kendi bilgisayarınızda çalıştırmak oldukça kolaydır. 

**1. Gerekli Kütüphaneleri Yükleyin:**
Terminal veya Komut Satırını (CMD) açarak gerekli paketleri yükleyin:
```bash
pip install -r requirements.txt
```
pip install customtkinter pillow

**2. Uygulamayı Başlatın:**
Proje dizinindeyken ana dosyayı çalıştırın:
```bash
python main.py
```

*(Not: Veritabanı dosyası (`izinport.db`) uygulamayı ilk kez çalıştırdığınızda otomatik olarak oluşturulacaktır.)*

---

## 🔑 Varsayılan Giriş Bilgileri

Sistem ilk kez kurulduğunda ana kontrolü ele alabilmeniz için varsayılan bir yönetici (Admin) hesabı oluşturulur:

*   **Kullanıcı Adı:** `admin`
*   **Şifre:** `admin123`

*(Sisteme giriş yaptıktan sonra yeni personeller ekleyebilir ve sistemi test edebilirsiniz.)*

---

## 📁 Proje Dosya Yapısı ve Mimari

Kod okunuşunu en üst düzeye çıkarmak için "Clean Code" prensipleri uygulanmış ve proje modüler hale getirilmiştir:

*   **`database.py`:** Veritabanı bağlantısı, tabloların (`users`, `leaves`) kurulumu ve şifre hashing işlemlerini barındırır.
*   **`utils.py`:** Sistemin beyni olan iş mantığı (business logic) buradadır. Hafta sonu ayıklama ve kıdem hesaplama fonksiyonları birimleri (Unit Testleri ile) içerir.
*   **`main.py`:** Uygulamanın giriş noktasıdır. Kullanıcı giriş ekranını barındırır ve yetkiye göre uygun panele yönlendirme yapar.
*   **`admin_panel.py`:** Yöneticilerin istatistikleri gördüğü, personel eklediği ve izinleri tek tıkla onaylayıp/reddettiği kontrol merkezidir.
*   **`user_panel.py`:** Personellerin güncel bakiyelerini, onay bekleyen izinlerini ve geçmişlerini takip edebildiği, yeni izin isteyebildiği modern gösterge panelidir.

---
*Bu proje yüksek standartlarda yazılım mimarisi prensiplerine uygun olarak sıfırdan analiz edilip kodlanmıştır.*
