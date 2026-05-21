import sqlite3
import hashlib
import os
import sys

DB_NAME = "izinport.db"

def hash_password(password: str) -> str:
    """Şifreleri SHA-256 algoritması ile güvenli bir şekilde özetler (hash)."""
    return hashlib.sha256(password.encode()).hexdigest()

def get_connection():
    """Veritabanı bağlantısı döndürür."""
    # Eğer program .exe olarak çalışıyorsa (sys.frozen), veritabanını .exe'nin yanına açar.
    # Normal python kodundan çalışırken ise mevcut kod klasörünü temel alır.
    if getattr(sys, 'frozen', False):
        proje_dizini = os.path.dirname(sys.executable)
    else:
        proje_dizini = os.path.dirname(os.path.abspath(__file__))
        
    db_path = os.path.join(proje_dizini, DB_NAME)
    return sqlite3.connect(db_path)

def setup_database():
    """Tabloları oluşturur ve gerekli ilk verileri (Kurucu Admin) girer."""
    conn = get_connection()
    cursor = conn.cursor()

    # Kullanıcılar Tablosu (users)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ad_soyad TEXT NOT NULL,
        kullanici_adi TEXT UNIQUE NOT NULL,
        sifre TEXT NOT NULL,
        rol TEXT NOT NULL,
        ise_giris_tarihi DATE NOT NULL,
        toplam_izin_hakki INTEGER NOT NULL,
        kullanilan_izin INTEGER DEFAULT 0,
        kalan_izin INTEGER NOT NULL
    )
    ''')

    # İzin Talepleri Tablosu (leaves)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        izin_turu TEXT NOT NULL,
        baslangic_tarihi DATE NOT NULL,
        bitis_tarihi DATE NOT NULL,
        kabul_edilen_gun INTEGER NOT NULL,
        aciklama TEXT,
        durum TEXT DEFAULT 'Bekliyor',
        talep_tarihi DATETIME DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    # --- LEAVES TABLOSU DİNAMİK SÜTUN KONTROLLERİ ---
    cursor.execute("PRAGMA table_info(leaves)")
    leave_columns = [column[1] for column in cursor.fetchall()]
    
    if "red_nedeni" not in leave_columns:
        cursor.execute("ALTER TABLE leaves ADD COLUMN red_nedeni TEXT")
        
    if "dosya_yolu" not in leave_columns:
        cursor.execute("ALTER TABLE leaves ADD COLUMN dosya_yolu TEXT")

    # --- USERS TABLOSU DİNAMİK PROFİL FOTOĞRAFI KONTROLÜ ---
    cursor.execute("PRAGMA table_info(users)")
    user_columns = [column[1] for column in cursor.fetchall()]

    if "profil_foto" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN profil_foto TEXT")

    # Edge Case Kontrolü: Admin hesabı önceden var mı?
    cursor.execute("SELECT COUNT(*) FROM users WHERE rol='admin'")
    admin_count = cursor.fetchone()[0]

    if admin_count == 0:
        # Sistem boşsa varsayılan admin hesabını oluşturuyoruz.
        # Kullanıcı Adı: admin | Şifre: admin123
        hashed_pw = hash_password("admin123")
        cursor.execute('''
        INSERT INTO users (ad_soyad, kullanici_adi, sifre, rol, ise_giris_tarihi, toplam_izin_hakki, kullanilan_izin, kalan_izin)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', ('Sistem Yöneticisi', 'admin', hashed_pw, 'admin', '2000-01-01', 30, 0, 30))
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    setup_database()
    print("[OK] Modul 1 Basarili: Veritabani semasi ve tablolar olusturuldu. Kurucu Admin hesabi eklendi.")