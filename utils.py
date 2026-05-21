from datetime import datetime, timedelta

STATUS_LABELS = {
    "Bekliyor": "Bekliyor",
    "Onaylandi": "Onaylandı",
    "Reddedildi": "Reddedildi",
}

TURKISH_MONTHS = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]

TURKISH_WEEKDAYS = [
    "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar",
]

def format_leave_status(status: str) -> str:
    """Veritabanındaki durum kodunu kullanıcıya gösterilecek etikete dönüştürür."""
    return STATUS_LABELS.get(status, status)

def parse_display_date(value: str) -> str:
    """GG/AA/YYYY girilen tarihi veritabaninin YYYY-MM-DD formatina cevirir."""
    value = (value or "").strip()
    for date_format in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, date_format).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError("Gecersiz tarih formati")

def format_display_date(value: str) -> str:
    """YYYY-MM-DD tarihi ekranda GG/AA/YYYY olarak gosterir."""
    if not value:
        return ""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return value

def format_turkish_long_date(value: datetime) -> str:
    """Sistem yerel ayarına bağlı kalmadan Türkçe uzun tarih üretir."""
    return f"{value.day} {TURKISH_MONTHS[value.month - 1]} {value.year}, {TURKISH_WEEKDAYS[value.weekday()]}"

def is_annual_leave_type(leave_type: str) -> bool:
    """Yıllık izin türünü Türkçe karakter bozulmalarına karşı toleranslı tanır."""
    text = (leave_type or "").strip().casefold()
    return text == "yıllık izin" or (
        text.startswith("y")
        and text.endswith("zin")
        and "mazeret" not in text
        and "rapor" not in text
    )

def calculate_leave_days(start_date_str: str, end_date_str: str) -> int:
    """
    Belirtilen iki tarih arasındaki gün sayısını hesaplar, ancak
    Cumartesi, Pazar ve Resmi Tatil günlerini sayıma dahil etmez (Sadece net iş günleri).
    Format: YYYY-MM-DD
    """
    # Sabit Türkiye Resmi Tatilleri (Ay, Gün) formatında
    OFFICIAL_HOLIDAYS = {
        (1, 1),   # Yılbaşı
        (4, 23),  # Ulusal Egemenlik ve Çocuk Bayramı
        (5, 1),   # Emek ve Dayanışma Günü
        (5, 19),  # Atatürk'ü Anma, Gençlik ve Spor Bayramı
        (7, 15),  # Demokrasi ve Milli Birlik Günü
        (8, 30),  # Zafer Bayramı
        (10, 29)  # Cumhuriyet Bayramı
    }

    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d")
    except ValueError:
        return 0 # Geçersiz format hatası

    if start_date > end_date:
        return 0 # Bitiş tarihi başlangıçtan önce olamaz

    days_count = 0
    current_date = start_date

    while current_date <= end_date:
        # Hafta sonu kontrolü (Cumartesi: 5, Pazar: 6)
        is_weekend = current_date.weekday() >= 5
        # Resmi tatil kontrolü
        is_official_holiday = (current_date.month, current_date.day) in OFFICIAL_HOLIDAYS
        
        # Eğer gün hafta sonu değilse ve resmi tatil değilse iş günü olarak ekle
        if not is_weekend and not is_official_holiday: 
            days_count += 1
            
        current_date += timedelta(days=1)

    return days_count

def count_weekend_days(start_date_str: str, end_date_str: str) -> int:
    """Belirtilen tarih aralığındaki Cumartesi-Pazar günlerini sayar."""
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d")
    except ValueError:
        return 0

    if start_date > end_date:
        return 0

    weekend_count = 0
    current_date = start_date
    while current_date <= end_date:
        if current_date.weekday() >= 5:
            weekend_count += 1
        current_date += timedelta(days=1)

    return weekend_count

def calculate_total_leave_rights(hire_date_str: str) -> int:
    """
    Personelin işe giriş tarihine göre yıllık izin hakkını hesaplar.
    Müşteri Kuralı:
    - 10 yıldan az ise: 20 Gün
    - 10 yıl ve üstü ise: 30 Gün
    """
    try:
        hire_date = datetime.strptime(hire_date_str, "%Y-%m-%d")
    except ValueError:
        return 20 # Geçersiz tarihte varsayılan en düşük hak verilir.

    today = datetime.today()
    years_of_service = today.year - hire_date.year
    if (today.month, today.day) < (hire_date.month, hire_date.day):
        years_of_service -= 1

    if years_of_service >= 10:
        return 30
    else:
        return 20

# --- Unit Test ---
if __name__ == "__main__":
    # Test 1: Hafta sonu düşümü
    # 2026-05-15 (Cuma) ile 2026-05-18 (Pazartesi) -> Cuma ve Pazartesi iş günü = 2 gün.
    leave_days = calculate_leave_days("2026-05-15", "2026-05-18")
    assert leave_days == 2, f"Hata! Beklenen: 2, Cikan: {leave_days}"
    print(f"[OK] Hafta sonu algoritmasi testten gecti (Cuma - Pzt arasi is gunu: {leave_days})")

    # Test 1.5: Yeni Eklenen Resmi Tatil Kontrolü
    # 2026-05-18 Pazartesi gününün 19 Mayıs (Salı) resmi tatiliyle birleştiği bir senaryo testi:
    # 2026-05-18 (Pazartesi) ile 2026-05-19 (Salı) -> Salı günü 19 Mayıs tatili olduğu için sadece 1 gün saymalı.
    holiday_test = calculate_leave_days("2026-05-18", "2026-05-19")
    assert holiday_test == 1, f"Hata! Resmi tatil düşülemedi. Beklenen: 1, Cikan: {holiday_test}"
    print(f"[OK] Resmi tatil devre dışı bırakma algoritması başarıyla çalışıyor (19 Mayıs testi: {holiday_test} iş günü)")

    # Test 2: Kıdem Hesaplama
    rights_10_plus = calculate_total_leave_rights("2015-01-01")
    assert rights_10_plus == 30, f"Hata! Beklenen: 30, Cikan: {rights_10_plus}"
    print(f"[OK] Kidem algoritmasi testten gecti (10 yildan fazla: {rights_10_plus} gun)")

    rights_less_10 = calculate_total_leave_rights("2020-01-01")
    assert rights_less_10 == 20, f"Hata! Beklenen: 20, Cikan: {rights_less_10}"
    print(f"[OK] Kidem algoritmasi testten gecti (10 yildan az: {rights_less_10} gun)")
    
    print("[OK] Modul 2 Basarili: Resmi tatiller dahil tüm iş mantığı fonksiyonları aktif.")