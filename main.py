import customtkinter as ctk
import os
import sys
import ctypes
from PIL import Image
from database import get_connection, hash_password, setup_database
from tkinter import messagebox

# Windows üzerinde program .exe olarak açıldığında arkadaki siyah CMD ekranını gizler
if sys.platform == "win32":
    ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)

def resource_path(relative_path):
    """ PyInstaller'ın geçici dizini (_MEIPASS) ile normal çalışma dizinini hatasız eşitler. """
    try:
        # PyInstaller .exe olarak çalışırken
        base_path = sys._MEIPASS
    except Exception:
        # Normal python main.py olarak çalışırken
        base_path = os.path.dirname(os.path.realpath(__file__))
        
    return os.path.join(base_path, relative_path)

# İlgili modüller import edildi
from admin_panel import AdminPanel
from user_panel import UserPanel

# Temel UI Ayarları
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("İzinPort - Giriş Yap")
        self.geometry("400x450")
        self.minsize(400, 450)
        self.resizable(False, False)

        self.frame = ctk.CTkFrame(self, fg_color="transparent")
        self.frame.place(relx=0.5, rely=0.5, anchor="center")

        # --- LOGO YÜKLEME (GÜNCELLENMİŞ) ---
        logo_path = resource_path("logo.png")
        
        # Eğer yukarıdaki yolda yoksa, direkt çalışma dizinini kontrol et (Yedek emniyet)
        if not os.path.exists(logo_path):
            logo_path = os.path.join(os.getcwd(), "logo.png")

        if os.path.exists(logo_path):
            self.logo_image = ctk.CTkImage(light_image=Image.open(logo_path),
                                           dark_image=Image.open(logo_path),
                                           size=(200, 133))
            self.logo_label = ctk.CTkLabel(self.frame, image=self.logo_image, text="")
            self.logo_label.pack(pady=(0, 10))
        else:
            print(f"[HATA] Logo şu konumda bulunamadı: {logo_path}")

        # Arayüz Elemanları
        self.lbl_title = ctk.CTkLabel(self.frame, text="İzinPort", font=ctk.CTkFont(size=32, weight="bold"))
        self.lbl_title.pack(pady=(0, 5))

        self.lbl_subtitle = ctk.CTkLabel(self.frame, text="Personel İzin Yönetim Sistemi", font=ctk.CTkFont(size=14))
        self.lbl_subtitle.pack(pady=(0, 30))

        self.entry_username = ctk.CTkEntry(self.frame, placeholder_text="Kullanıcı Adı", width=250, height=40)
        self.entry_username.pack(pady=10)

        self.pass_frame = ctk.CTkFrame(self.frame, fg_color="transparent")
        self.pass_frame.pack(pady=10)

        self.entry_password = ctk.CTkEntry(self.pass_frame, placeholder_text="Şifre", show="*", width=210, height=40)
        self.entry_password.pack(side="left")

        self.password_visible = False  
        self.btn_show_pass = ctk.CTkButton(self.pass_frame, text="👁", width=40, height=40, 
                                           fg_color=("#F9F9FA", "#343b4c"), border_width=2,
                                           border_color=("#979da7", "#565b6e"), command=self.toggle_password)
        self.btn_show_pass.pack(side="left")

        self.btn_login = ctk.CTkButton(self.frame, text="Giriş Yap", width=250, height=40, font=ctk.CTkFont(weight="bold"), command=self.handle_login)
        self.btn_login.pack(pady=20)

        self.lbl_error = ctk.CTkLabel(self.frame, text="", text_color="red")
        self.lbl_error.pack(pady=5)

    def toggle_password(self):
        if self.password_visible:
            self.entry_password.configure(show="*")
            self.btn_show_pass.configure(text="👁")
            self.password_visible = False
        else:
            self.entry_password.configure(show="")
            self.btn_show_pass.configure(text="🔒")
            self.password_visible = True

    def handle_login(self):
        username = self.entry_username.get().strip()
        password = self.entry_password.get().strip()

        if not username or not password:
            self.lbl_error.configure(text="Lütfen tüm alanları doldurun.")
            return

        hashed_pw = hash_password(password)
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id, ad_soyad, rol FROM users WHERE kullanici_adi=? AND sifre=?", (username, hashed_pw))
            user = cursor.fetchone()
            conn.close()

            if user:
                user_id, ad_soyad, rol = user
                self.withdraw()
                if rol == 'admin': AdminPanel(self, user_id, ad_soyad)
                else: UserPanel(self, user_id, ad_soyad)
            else:
                self.lbl_error.configure(text="Kullanıcı adı veya şifre hatalı!")
        except Exception as e:
            self.lbl_error.configure(text="Veritabanı hatası!")
            print(f"[ERR] {e}")

if __name__ == "__main__":
    setup_database()
    app = LoginWindow()
    app.mainloop()