import customtkinter as ctk
import os
import sqlite3
import webbrowser
import shutil
import sys
import re
from PIL import Image, ImageDraw, ImageOps
from tkinter import ttk, messagebox, filedialog
from database import get_connection, hash_password
from utils import calculate_total_leave_rights, format_leave_status, format_turkish_long_date, is_annual_leave_type
from datetime import datetime

# --- .EXE PAKETİ İÇİN DİNAMİK KLASÖR YOLU AYARI ---
if getattr(sys, 'frozen', False):
    proje_dizini = os.path.dirname(sys.executable)
else:
    proje_dizini = os.path.dirname(os.path.abspath(__file__))

class AdminPanel(ctk.CTkToplevel):
    def __init__(self, parent, user_id, user_name):
        super().__init__(parent)
        self.parent = parent
        self.user_id = user_id
        
        self.title("İzinPort - Yönetici Paneli")
        self.geometry("1000x600")
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Grid Layout 1x2 (Sidebar + Main Content)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.create_sidebar()
        self.create_main_frame()
        
        # Başlangıçta Dashboard açılsın
        self.current_view = "dashboard"
        self.show_dashboard()

    def on_closing(self):
        """Pencere çarpıdan kapatıldığında tüm uygulamayı sonlandırır."""
        self.destroy()
        self.parent.destroy() 

    def make_circle_image(self, image_path, size=(110, 110)):
        """Hangi çözünürlükte olursa olsun resmi tam yuvarlak formata zorlar ve maskeler."""
        try:
            img = Image.open(image_path).convert("RGBA")
            img = ImageOps.fit(img, size, Image.Resampling.LANCZOS)
            
            mask = Image.new("L", size, 0)
            draw = ImageDraw.Draw(mask)
            draw.ellipse((0, 0) + size, fill=255)
            
            output = Image.new("RGBA", size, (0, 0, 0, 0))
            output.paste(img, (0, 0), mask=mask)
            return output
        except Exception:
            return None

    def get_default_avatar(self, size=(110, 110)):
        """Yazı çakışmalarını engellemek için kod içinde dinamik, şık bir yuvarlak silüet görseli üretir."""
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((0, 0) + size, fill=(71, 85, 105, 255))
        draw.ellipse((40, 25, 70, 55), fill=(241, 245, 249, 255))
        draw.chord((20, 60, 90, 120), start=180, end=360, fill=(241, 245, 249, 255))
        return img

    def create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)

        # Logo section in sidebar
        logo_path = os.path.join(proje_dizini, "logo.png")
        if os.path.exists(logo_path):
            self.logo_image = ctk.CTkImage(light_image=Image.open(logo_path),
                                           dark_image=Image.open(logo_path),
                                           size=(160, 106))
            self.logo_img_label = ctk.CTkLabel(self.sidebar_frame, image=self.logo_image, text="")
            self.logo_img_label.grid(row=0, column=0, padx=20, pady=(30, 5))

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="İzinPort Admin", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=1, column=0, padx=20, pady=(0, 20))

        self.btn_dash = ctk.CTkButton(self.sidebar_frame, text="📊 Dashboard", command=self.show_dashboard)
        self.btn_dash.grid(row=2, column=0, padx=20, pady=10)

        self.btn_personnel = ctk.CTkButton(self.sidebar_frame, text="👥 Personeller", command=self.show_personnel)
        self.btn_personnel.grid(row=3, column=0, padx=20, pady=10)

        self.btn_leaves = ctk.CTkButton(self.sidebar_frame, text="📝 İzin Talepleri", command=self.show_leaves)
        self.btn_leaves.grid(row=4, column=0, padx=20, pady=10)

        # YENİ MENÜ BUTONU: İzin Sorgulama Ekranı
        self.btn_search_history = ctk.CTkButton(self.sidebar_frame, text="🔍 İzin Geçmişi", command=self.show_search_history)
        self.btn_search_history.grid(row=5, column=0, padx=20, pady=10, sticky="n")

        self.btn_logout = ctk.CTkButton(self.sidebar_frame, text="Çıkış Yap", fg_color="transparent", border_width=2, text_color=("gray10", "#DCE4EE"), command=self.logout)
        self.btn_logout.grid(row=6, column=0, padx=20, pady=20)

    def create_main_frame(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(2, weight=1)

    def clear_main_frame(self):
        """Yeni menüye tıklandığında mevcut ekranı temizler."""
        for widget in self.main_frame.winfo_children():
            widget.destroy()
        self.main_frame.grid_rowconfigure(1, weight=0)
        self.main_frame.grid_rowconfigure(2, weight=1)

    def logout(self):
        self.destroy()
        self.parent.deiconify() 
        self.parent.entry_password.delete(0, 'end')

    # ---------------------------------------------------------
    # 1. DASHBOARD SAYFASI
    # ---------------------------------------------------------
    def show_dashboard(self):
        self.current_view = "dashboard"
        self.clear_main_frame()
        
        header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        title = ctk.CTkLabel(header_frame, text="Yönetim Paneli", font=ctk.CTkFont(size=32, weight="bold"))
        title.pack(side="left", anchor="w")
        
        today_str = format_turkish_long_date(datetime.now())
        date_lbl = ctk.CTkLabel(header_frame, text=today_str, font=ctk.CTkFont(size=14), text_color="gray")
        date_lbl.pack(side="right", anchor="e")

        conn = get_connection()
        c = conn.cursor()
        
        c.execute("SELECT COUNT(*) FROM users WHERE rol='personel'")
        total_staff = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM leaves WHERE durum='Bekliyor'")
        pending = c.fetchone()[0]
        
        today_iso = datetime.now().strftime("%Y-%m-%d")
        c.execute("SELECT COUNT(*) FROM leaves WHERE durum='Onaylandi' AND ? BETWEEN baslangic_tarihi AND bitis_tarihi", (today_iso,))
        on_leave_today = c.fetchone()[0]
        
        c.execute("SELECT SUM(kullanilan_izin) FROM users WHERE rol='personel'")
        total_used = c.fetchone()[0] or 0

        stats_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        stats_frame.grid(row=1, column=0, sticky="ew")
        stats_frame.grid_columnconfigure((0,1,2,3), weight=1)

        self._create_stat_card(stats_frame, "👥 Toplam Personel", str(total_staff), 0, "#1f6aa5")
        self._create_stat_card(stats_frame, "⏳ Bekleyen Onay", str(pending), 1, "#e67e22" if pending > 0 else "#2ecc71")
        self._create_stat_card(stats_frame, "🏖️ Bugün İzinli", str(on_leave_today), 2, "#9b59b6")
        self._create_stat_card(stats_frame, "📈 Toplam Kullanım", f"{total_used} Gün", 3, "#27ae60")

        lower_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        lower_frame.grid(row=2, column=0, sticky="nsew", pady=20)
        lower_frame.grid_columnconfigure(0, weight=3) 
        lower_frame.grid_columnconfigure(1, weight=2) 

        recent_req_frame = ctk.CTkFrame(lower_frame)
        recent_req_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        ctk.CTkLabel(recent_req_frame, text="Son İzin Talepleri", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=10, padx=15, anchor="w")
        
        cols = ("isim", "tur", "gun", "durum")
        tree_mini = ttk.Treeview(recent_req_frame, columns=cols, show="headings", height=8)
        tree_mini.heading("isim", text="Personel")
        tree_mini.heading("tur", text="Tür")
        tree_mini.heading("gun", text="Süre")
        tree_mini.heading("durum", text="Durum")
        
        tree_mini.column("isim", width=120)
        tree_mini.column("tur", width=100)
        tree_mini.column("gun", width=50, anchor="center")
        tree_mini.column("durum", width=80, anchor="center")
        
        tree_mini.pack(padx=15, pady=(0, 15), fill="both", expand=True)
        
        c.execute('''SELECT u.ad_soyad, l.izin_turu, l.kabul_edilen_gun, l.durum 
                     FROM leaves l JOIN users u ON l.user_id = u.id 
                     ORDER BY l.id DESC LIMIT 5''')
        for row in c.fetchall():
            tree_mini.insert("", "end", values=(row[0], row[1], row[2], format_leave_status(row[3])))

        right_panel = ctk.CTkFrame(lower_frame, fg_color="transparent")
        right_panel.grid(row=0, column=1, sticky="nsew")

        actions_frame = ctk.CTkFrame(right_panel)
        actions_frame.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(actions_frame, text="Hızlı İşlemler", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        ctk.CTkButton(actions_frame, text="+ Personel Ekle", command=self.open_add_personnel_modal, fg_color="#2ecc71", hover_color="#27ae60").pack(pady=5, padx=20, fill="x")
        ctk.CTkButton(actions_frame, text="📋 Tüm Talepler", command=self.show_leaves).pack(pady=5, padx=20, fill="x")

        info_frame = ctk.CTkFrame(right_panel)
        info_frame.pack(fill="both", expand=True)
        ctk.CTkLabel(info_frame, text="Sistem Özeti", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        c.execute("SELECT COUNT(*) FROM leaves WHERE izin_turu='Yıllık İzin'")
        yillik_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM leaves WHERE izin_turu='Mazeret İzni'")
        mazeret_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM leaves WHERE izin_turu='Rapor'")
        rapor_count = c.fetchone()[0]
        
        total_all = (yillik_count + mazeret_count + rapor_count) or 1
        
        self._create_mini_bar(info_frame, "Yıllık İzin", yillik_count / total_all, "#3498db")
        self._create_mini_bar(info_frame, "Mazeret İzni", mazeret_count / total_all, "#e67e22")
        self._create_mini_bar(info_frame, "Rapor", rapor_count / total_all, "#e74c3c")

        conn.close()

    def _create_stat_card(self, parent, title, value, col, accent_color):
        card = ctk.CTkFrame(parent)
        card.grid(row=0, column=col, padx=5, sticky="ew")
        
        accent = ctk.CTkFrame(card, height=4, fg_color=accent_color)
        accent.pack(fill="x", side="top")
        
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        card_lbl = ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=28, weight="bold"), text_color=accent_color)
        card_lbl.pack(pady=(0, 15))

    def _create_mini_bar(self, parent, label, ratio, color):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=12)).pack(side="left")
        
        bar_bg = ctk.CTkFrame(frame, height=10, fg_color="#34495e", width=120)
        bar_bg.pack(side="right", pady=5)
        bar_bg.pack_propagate(False)
        
        bar_fg = ctk.CTkFrame(bar_bg, height=10, fg_color=color, width=int(120 * ratio))
        bar_fg.pack(side="left")

    # ---------------------------------------------------------
    # 2. PERSONEL YÖNETİMİ SAYFASI
    # ---------------------------------------------------------
    def show_personnel(self):
        self.current_view = "personnel"
        self.clear_main_frame()
        title = ctk.CTkLabel(self.main_frame, text="Personel Yönetimi", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, sticky="w", pady=(0, 20))

        frame_btns = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        frame_btns.grid(row=1, column=0, sticky="e", pady=(0, 10))

        btn_add = ctk.CTkButton(frame_btns, text="+ Yeni Personel Ekle", font=ctk.CTkFont(weight="bold"), command=self.open_add_personnel_modal)
        btn_add.pack(side="left", padx=(0, 10))

        btn_edit = ctk.CTkButton(frame_btns, text="Seçileni Düzenle", fg_color="#e67e22", hover_color="#d35400", font=ctk.CTkFont(weight="bold"), command=self.open_edit_personnel_modal)
        btn_edit.pack(side="left", padx=(0, 10))

        btn_delete = ctk.CTkButton(frame_btns, text="Seçileni Sil", fg_color="#dc3545", hover_color="#c82333", font=ctk.CTkFont(weight="bold"), command=self.delete_selected_personnel)
        btn_delete.pack(side="left")

        tree_frame = ctk.CTkFrame(self.main_frame)
        tree_frame.grid(row=2, column=0, sticky="nsew", pady=10)
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        columns = ("id", "isim", "kullanici_adi", "ise_giriş", "kalan_izin")
        self.tree_staff = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_staff.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree_staff.xview)
        self.tree_staff.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_staff.heading("id", text="ID")
        self.tree_staff.heading("isim", text="Ad Soyad")
        self.tree_staff.heading("kullanici_adi", text="Kullanıcı Adı")
        self.tree_staff.heading("ise_giriş", text="İşe Giriş Tarihi")
        self.tree_staff.heading("kalan_izin", text="Kalan İzin")
        
        self.tree_staff.column("id", width=50, stretch=False, minwidth=50, anchor="center")
        self.tree_staff.column("isim", width=180, stretch=False, minwidth=100)
        self.tree_staff.column("kullanici_adi", width=150, stretch=False, minwidth=100)
        self.tree_staff.column("ise_giriş", width=120, stretch=False, minwidth=100)
        self.tree_staff.column("kalan_izin", width=100, stretch=False, minwidth=80, anchor="center")
        
        self.tree_staff.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.load_personnel_data()

    def load_personnel_data(self):
        if not hasattr(self, "tree_staff") or not self.tree_staff.winfo_exists():
            return
            
        for item in self.tree_staff.get_children():
            self.tree_staff.delete(item)
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id, ad_soyad, kullanici_adi, ise_giris_tarihi, kalan_izin FROM users WHERE rol='personel'")
        for row in c.fetchall():
            tarih_obj = datetime.strptime(row[3], "%Y-%m-%d").date()
            gosterim_tarihi = tarih_obj.strftime("%d/%m/%Y")
            display_row = (row[0], row[1], row[2], gosterim_tarihi, row[4])
            self.tree_staff.insert("", "end", values=display_row)
        conn.close()

    def refresh_current_view(self):
        if self.current_view == "dashboard":
            self.show_dashboard()
        elif self.current_view == "personnel":
            self.load_personnel_data()
        elif self.current_view == "leaves":
            self.load_leaves_data()

    def get_selected_personnel_id(self):
        if not hasattr(self, "tree_staff") or not self.tree_staff.winfo_exists():
            return None

        selected = self.tree_staff.focus()
        if not selected:
            messagebox.showinfo("Bilgi", "Lütfen işlem yapılacak personeli seçin.")
            return None

        return self.tree_staff.item(selected)["values"][0]

    # ==================== PERSONEL EKLEME PENCERESİ ====================
    def open_add_personnel_modal(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Yeni Personel Ekle")
        modal.geometry("680x480")
        modal.minsize(680, 480)
        modal.grab_set() 

        lbl_head = ctk.CTkLabel(modal, text="Yeni Personel Kayıt Formu", font=ctk.CTkFont(size=22, weight="bold"))
        lbl_head.grid(row=0, column=0, columnspan=2, sticky="w", padx=25, pady=(20, 10))

        modal.grid_columnconfigure(0, weight=55)
        modal.grid_columnconfigure(1, weight=45)

        form_frame = ctk.CTkFrame(modal, corner_radius=15)
        form_frame.grid(row=1, column=0, sticky="nsew", padx=(25, 10), pady=(0, 25))

        ctk.CTkLabel(form_frame, text="Ad Soyad", font=ctk.CTkFont(weight="bold")).pack(pady=(15, 2), padx=20, anchor="w")
        ent_name = ctk.CTkEntry(form_frame, placeholder_text="Ad Soyad")
        ent_name.pack(pady=(0, 8), padx=20, fill="x")

        ctk.CTkLabel(form_frame, text="Kullanıcı Adı", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_usr = ctk.CTkEntry(form_frame, placeholder_text="Kullanıcı Adı")
        ent_usr.pack(pady=(0, 8), padx=20, fill="x")

        ctk.CTkLabel(form_frame, text="Başlangıç Şifresi", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_pass = ctk.CTkEntry(form_frame, placeholder_text="Şifre Girin", show="*")
        ent_pass.pack(pady=(0, 8), padx=20, fill="x")

        ctk.CTkLabel(form_frame, text="İşe Giriş Tarihi (GG/AA/YYYY)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_date = ctk.CTkEntry(form_frame, placeholder_text="İşe Giriş (GG/AA/YYYY)")
        ent_date.insert(0, "01/01/2020") 
        ent_date.pack(pady=(0, 15), padx=20, fill="x")
        ent_date.bind("<KeyRelease>", lambda event: self.admin_tarih_formatla(ent_date, event))

        profile_card = ctk.CTkFrame(modal, corner_radius=15, fg_color=("#f2f4f7", "#1e293b"))
        profile_card.grid(row=1, column=1, sticky="nsew", padx=(10, 25), pady=(0, 25))
        profile_card.grid_columnconfigure(0, weight=1)

        default_pil = self.get_default_avatar()
        default_img = ctk.CTkImage(light_image=default_pil, dark_image=default_pil, size=(110, 110))

        self.lbl_avatar_preview_add = ctk.CTkLabel(profile_card, image=default_img, text="")
        self.lbl_avatar_preview_add.pack(pady=(35, 10))

        self.admin_secilen_foto_yolu = None
        btn_pic = ctk.CTkButton(profile_card, text="📁 Profil Fotoğrafı Seç", fg_color="#2e7d32", hover_color="#1b5e20", font=ctk.CTkFont(weight="bold"), command=lambda: self.admin_bilgisayardan_foto_sec("add"))
        btn_pic.pack(pady=5, padx=20, fill="x")
        
        self.lbl_foto_durum_ekle = ctk.CTkLabel(profile_card, text="Fotoğraf seçilmedi (Varsayılan)", text_color="gray", font=ctk.CTkFont(size=11))
        self.lbl_foto_durum_ekle.pack(pady=(0, 15))

        def save():
            name = ent_name.get().strip()
            usr = ent_usr.get().strip()
            pw = ent_pass.get().strip()
            display_date = ent_date.get().strip()
            
            if not all([name, usr, pw, display_date]):
                messagebox.showwarning("Eksik Bilgi", "Lütfen tüm form alanlarını eksiksiz doldurun.")
                return

            if not re.match(r"^[a-zA-ZçÇğĞıİöÖşŞüÜ\s]+$", name):
                messagebox.showwarning("Geçersiz İsim", "Ad Soyad alanı sadece harflerden ve boşluktan oluşabilir. Sayı veya özel karakter içeremez!")
                return

            # --- TÜRKÇE KARAKTER DESTEKLİ KULLANICI ADI FİLTRESİ ---
            if not re.match(r"^[a-z0-9.çğıöşü]+$", usr):
                messagebox.showwarning("Geçersiz Kullanıcı Adı", "Kullanıcı adı sadece küçük harf, Türkçe karakterler, sayı ve nokta (.) işaretinden oluşabilir. Boşluk veya harici sembol içeremez!")
                return
                
            try:
                input_date = datetime.strptime(display_date, "%d/%m/%Y").date()
                db_date_str = input_date.strftime("%Y-%m-%d")
            except ValueError:
                messagebox.showwarning("Hatalı Tarih", "İşe giriş tarihi GG/AA/YYYY formatında olmalıdır. Örn: 16/05/2026")
                return
            if input_date > datetime.today().date():
                messagebox.showwarning("Hatalı Tarih", "İşe giriş tarihi bugünden ileri bir tarih olamaz.")
                return
            
            final_foto_db_yolu = None
            if self.admin_secilen_foto_yolu:
                klasor_yolu = os.path.join(proje_dizini, "profil_resimleri")
                if not os.path.exists(klasor_yolu): os.makedirs(klasor_yolu)
                uzanti = os.path.splitext(self.admin_secilen_foto_yolu)[1]
                yeni_isim = f"{usr}_profil{uzanti}"
                hedef_tam_yol = os.path.join(klasor_yolu, yeni_isim)
                try:
                    circle_img = self.make_circle_image(self.admin_secilen_foto_yolu)
                    if circle_img: circle_img.save(hedef_tam_yol, "PNG")
                    else: shutil.copy(self.admin_secilen_foto_yolu, hedef_tam_yol)
                    final_foto_db_yolu = os.path.join("profil_resimleri", yeni_isim)
                except Exception as e:
                    messagebox.showerror("Hata", f"Profil resmi kopyalanamadı: {e}")
                    return

            rights = calculate_total_leave_rights(db_date_str)
            hpw = hash_password(pw)
            conn = None
            try:
                conn = get_connection()
                c = conn.cursor()
                c.execute('''INSERT INTO users (ad_soyad, kullanici_adi, sifre, rol, ise_giris_tarihi, toplam_izin_hakki, kalan_izin, profil_foto) 
                             VALUES (?, ?, ?, 'personel', ?, ?, ?, ?)''', (name, usr, hpw, db_date_str, rights, rights, final_foto_db_yolu))
                conn.commit()
                messagebox.showinfo("Başarılı", f"Personel başarıyla eklendi!\nHizmet süresine göre yıllık izni: {rights} Gün olarak atandı.")
                modal.destroy()
                self.refresh_current_view()
            except sqlite3.IntegrityError:
                messagebox.showerror("Hata", "Bu kullanıcı adı zaten alınmış.")
            except Exception as e:
                messagebox.showerror("Hata", f"Personel eklenirken veritabanı hatası oluştu: {str(e)}")
            finally:
                if conn: conn.close()

        btn_save_main = ctk.CTkButton(profile_card, text="Personeli Kaydet ✔", height=38, font=ctk.CTkFont(size=13, weight="bold"), command=save)
        btn_save_main.pack(pady=(10, 20), padx=20, fill="x")

    # ==================== PERSONEL DÜZENLEME PENCERESİ ====================
    def open_edit_personnel_modal(self):
        personnel_id = self.get_selected_personnel_id()
        if personnel_id is None: return

        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT ad_soyad, kullanici_adi, ise_giris_tarihi, kullanilan_izin, profil_foto FROM users WHERE id=? AND rol='personel'", (personnel_id,))
        personnel = c.fetchone()
        conn.close()

        if personnel is None:
            messagebox.showerror("Hata", "Seçilen personel bulunamadı.")
            self.load_personnel_data()
            return

        current_name, current_username, current_hire_date, used_days, current_db_foto = personnel
        
        tarih_obj = datetime.strptime(current_hire_date, "%Y-%m-%d").date()
        current_display_date = tarih_obj.strftime("%d/%m/%Y")

        modal = ctk.CTkToplevel(self)
        modal.title("Personel Düzenle")
        modal.geometry("680x500")
        modal.minsize(680, 500)
        modal.grab_set()

        lbl_head = ctk.CTkLabel(modal, text="Personel Bilgilerini Düzenle", font=ctk.CTkFont(size=22, weight="bold"))
        lbl_head.grid(row=0, column=0, columnspan=2, sticky="w", padx=25, pady=(20, 10))

        modal.grid_columnconfigure(0, weight=55)
        modal.grid_columnconfigure(1, weight=45)

        form_frame = ctk.CTkFrame(modal, corner_radius=15)
        form_frame.grid(row=1, column=0, sticky="nsew", padx=(25, 10), pady=(0, 25))

        ctk.CTkLabel(form_frame, text="Ad Soyad", font=ctk.CTkFont(weight="bold")).pack(pady=(12, 2), padx=20, anchor="w")
        ent_name = ctk.CTkEntry(form_frame, width=250)
        ent_name.insert(0, current_name)
        ent_name.pack(pady=(0, 8), padx=20, fill="x")

        ctk.CTkLabel(form_frame, text="Kullanıcı Adı", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_usr = ctk.CTkEntry(form_frame, width=250)
        ent_usr.insert(0, current_username)
        ent_usr.pack(pady=(0, 8), padx=20, fill="x")

        ctk.CTkLabel(form_frame, text="İşe Giriş Tarihi (GG/AA/YYYY)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_date = ctk.CTkEntry(form_frame, width=250)
        ent_date.insert(0, current_display_date)
        ent_date.pack(pady=(0, 8), padx=20, fill="x")
        ent_date.bind("<KeyRelease>", lambda event: self.admin_tarih_formatla(ent_date, event))

        ctk.CTkLabel(form_frame, text="Yeni Şifre (boş bırakılırsa değişmez)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=20, anchor="w")
        ent_pass = ctk.CTkEntry(form_frame, placeholder_text="Yeni Şifre Girin", show="*", width=250)
        ent_pass.pack(pady=(0, 15), padx=20, fill="x")

        profile_card = ctk.CTkFrame(modal, corner_radius=15, fg_color=("#f2f4f7", "#1e293b"))
        profile_card.grid(row=1, column=1, sticky="nsew", padx=(10, 25), pady=(0, 25))
        profile_card.grid_columnconfigure(0, weight=1)
        
        foto_yuklendi = False
        if current_db_foto:
            tam_yol = os.path.join(proje_dizini, current_db_foto)
            if os.path.exists(tam_yol):
                try:
                    circle_pil = self.make_circle_image(tam_yol)
                    if circle_pil:
                        img_obj = ctk.CTkImage(light_image=circle_pil, dark_image=circle_pil, size=(110, 110))
                        self.lbl_avatar_preview_edit = ctk.CTkLabel(profile_card, image=img_obj, text="")
                        foto_yuklendi = True
                except Exception:
                    foto_yuklendi = False

        if not foto_yuklendi:
            default_pil = self.get_default_avatar()
            default_img = ctk.CTkImage(light_image=default_pil, dark_image=default_pil, size=(110, 110))
            self.lbl_avatar_preview_edit = ctk.CTkLabel(profile_card, image=default_img, text="")

        self.lbl_avatar_preview_edit.pack(pady=(35, 10))

        btn_pic = ctk.CTkButton(profile_card, text="📁 Yeni Fotoğraf Seç", fg_color="#e67e22", hover_color="#d35400", font=ctk.CTkFont(weight="bold"), command=lambda: self.admin_bilgisayardan_foto_sec("edit"))
        btn_pic.pack(pady=5, padx=20, fill="x")
        
        self.lbl_foto_durum_duzenle = ctk.CTkLabel(profile_card, text="Değişiklik yok (Eski resim korunacak)", text_color="gray", font=ctk.CTkFont(size=11))
        self.lbl_foto_durum_duzenle.pack(pady=(0, 15))

        def save_edit():
            name = ent_name.get().strip()
            usr = ent_usr.get().strip()
            display_date = ent_date.get().strip()
            new_password = ent_pass.get().strip()

            if not all([name, usr, display_date]):
                messagebox.showwarning("Eksik Bilgi", "Ad soyad, kullanıcı adı ve işe giriş tarihi alanları boş bırakılamaz.")
                return

            if not re.match(r"^[a-zA-ZçÇğĞıİöÖşŞüÜ\s]+$", name):
                messagebox.showwarning("Geçersiz İsim", "Ad Soyad alanı sadece harflerden ve boşluktan oluşabilir. Sayı veya özel karakter içeremez!")
                return

            # --- TÜRKÇE KARAKTER DESTEKLİ KULLANICI ADI FİLTRESİ (DÜZENLEME) ---
            if not re.match(r"^[a-z0-9.çğıöşü]+$", usr):
                messagebox.showwarning("Geçersiz Kullanıcı Adı", "Kullanıcı adı sadece küçük harf, Türkçe karakterler, sayı ve nokta (.) işaretinden oluşabilir. Boşluk veya başka bir sembol içeremez!")
                return

            try:
                input_date = datetime.strptime(display_date, "%d/%m/%Y").date()
                db_date_str = input_date.strftime("%Y-%m-%d")
            except ValueError:
                messagebox.showwarning("Hatalı Tarih", "İşe giriş tarihi GG/AA/YYYY formatında olmalıdır. Örn: 16/05/2026")
                return

            if input_date > datetime.today().date():
                messagebox.showwarning("Hatalı Tarih", "İşe giriş tarihi bugünden ileri bir tarih olamaz.")
                return

            rights = calculate_total_leave_rights(db_date_str)
            remaining = rights - used_days
            if remaining < 0:
                messagebox.showerror(
                    "İzin Bakiyesi Hatası",
                    f"Bu değişiklik personelin kalan iznini negatif yapar.\n\n"
                    f"Yeni yıllık izin hakkı: {rights} Gün\nKullanılmış yıllık izin: {used_days} Gün"
                )
                return

            conn = get_connection()
            c = conn.cursor()

            if self.admin_secilen_foto_yolu:
                klasor_yolu = os.path.join(proje_dizini, "profil_resimleri")
                if not os.path.exists(klasor_yolu): os.makedirs(klasor_yolu)
                
                uzanti = os.path.splitext(self.admin_secilen_foto_yolu)[1]
                yeni_isim = f"{usr}_profil{uzanti}"
                hedef_tam_yol = os.path.join(klasor_yolu, yeni_isim)
                
                try:
                    circle_img = self.make_circle_image(self.admin_secilen_foto_yolu)
                    if circle_img: circle_img.save(hedef_tam_yol, "PNG")
                    else: shutil.copy(self.admin_secilen_foto_yolu, hedef_tam_yol)
                    db_resim_yolu = os.path.join("profil_resimleri", yeni_isim)
                    c.execute("UPDATE users SET profil_foto=? WHERE id=?", (db_resim_yolu, personnel_id))
                except Exception as e:
                    messagebox.showerror("Hata", f"Profil resmi güncellenemedi: {e}")
                    conn.close()
                    return

            try:
                if new_password:
                    c.execute('''UPDATE users
                                 SET ad_soyad=?, kullanici_adi=?, sifre=?, ise_giris_tarihi=?, toplam_izin_hakki=?, kalan_izin=?
                                 WHERE id=? AND rol='personel' ''', (name, usr, hash_password(new_password), db_date_str, rights, remaining, personnel_id))
                else:
                    c.execute('''UPDATE users
                                 SET ad_soyad=?, kullanici_adi=?, ise_giris_tarihi=?, toplam_izin_hakki=?, kalan_izin=?
                                 WHERE id=? AND rol='personel' ''', (name, usr, db_date_str, rights, remaining, personnel_id))
                conn.commit()
                messagebox.showinfo("Başarılı", "Personel bilgileri güncellendi.")
                modal.destroy()
                self.refresh_current_view()
            except sqlite3.IntegrityError:
                messagebox.showerror("Hata", "Bu kullanıcı adı başka bir personel tarafından kullanılıyor.")
            except Exception as e:
                messagebox.showerror("Hata", f"Personel güncellenirken veritabanı hatası oluştu: {str(e)}")
            finally:
                conn.close()

        btn_update_main = ctk.CTkButton(profile_card, text="Değişiklikleri Kaydet 💾", height=38, font=ctk.CTkFont(size=13, weight="bold"), command=save_edit)
        btn_update_main.pack(pady=(10, 20), padx=20, fill="x")

    def admin_bilgisayardan_foto_sec(self, mode):
        dosya = filedialog.askopenfilename(
            title="Personel Profil Fotoğrafı Seçin",
            filetypes=[("Resim Dosyaları", "*.png *.jpg *.jpeg")]
        )
        if dosya:
            self.admin_secilen_foto_yolu = dosya
            ad = os.path.basename(dosya)
            
            circle_pil_img = self.make_circle_image(dosya)
            if circle_pil_img:
                live_img = ctk.CTkImage(light_image=circle_pil_img, dark_image=circle_pil_img, size=(110, 110))
            else:
                live_img = None

            if mode == "add":
                if hasattr(self, "lbl_foto_durum_ekle") and self.lbl_foto_durum_ekle.winfo_exists():
                    self.lbl_foto_durum_ekle.configure(text=f"✓ Seçildi: {ad}", text_color="#2ecc71")
                if live_img and hasattr(self, "lbl_avatar_preview_add") and self.lbl_avatar_preview_add.winfo_exists():
                    self.lbl_avatar_preview_add.configure(image=live_img)
            elif mode == "edit":
                if hasattr(self, "lbl_foto_durum_duzenle") and self.lbl_foto_durum_duzenle.winfo_exists():
                    self.lbl_foto_durum_duzenle.configure(text=f"✓ Değişti: {ad}", text_color="#2ecc71")
                if live_img and hasattr(self, "lbl_avatar_preview_edit") and self.lbl_avatar_preview_edit.winfo_exists():
                    self.lbl_avatar_preview_edit.configure(image=live_img)

    # ==================== KAZIYICI SİLME OPERASYONU ====================
    def delete_selected_personnel(self):
        personnel_id = self.get_selected_personnel_id()
        if personnel_id is None: return

        conn = get_connection()
        c = conn.cursor()
        
        c.execute("SELECT ad_soyad, profil_foto FROM users WHERE id=? AND rol='personel'", (personnel_id,))
        personnel = c.fetchone()
        
        c.execute("SELECT COUNT(*), dosya_yolu FROM leaves WHERE user_id=?", (personnel_id,))
        leave_info = c.fetchone()
        leave_count = leave_info[0]
        
        c.execute("SELECT dosya_yolu FROM leaves WHERE user_id=? AND dosya_yolu IS NOT NULL", (personnel_id,))
        rapor_dosyalari = [row[0] for row in c.fetchall()]
        conn.close()

        if personnel is None: 
            messagebox.showerror("Hata", "Seçilen personel bulunamadı.")
            return

        name, db_profil_foto = personnel
        confirm_message = f"{name} adlı personel silinecek."
        if leave_count > 0:
            confirm_message += f"\nBu personele ait {leave_count} izin kaydı ve yüklediği tüm belgeler (PDF) de silinecek."
        confirm_message += "\n\nDevam etmek istiyor musunuz?"

        if not messagebox.askyesno("Personel Sil", confirm_message):
            return

        if db_profil_foto:
            tam_profil_yolu = os.path.join(proje_dizini, db_profil_foto)
            if os.path.exists(tam_profil_yolu):
                try:
                    os.remove(tam_profil_yolu)
                except Exception as e:
                    print(f"[UYARI] Profil fotoğrafı diskten silinemedi: {e}")

        for rapor_yolu in rapor_dosyalari:
            if rapor_yolu:
                if not os.path.isabs(rapor_yolu):
                    tam_rapor_yolu = os.path.join(proje_dizini, rapor_yolu)
                else:
                    tam_rapor_yolu = rapor_yolu

                if os.path.exists(tam_rapor_yolu):
                    try:
                        os.remove(tam_rapor_yolu)
                    except Exception as e:
                        print(f"[UYARI] Rapor dosyası diskten silinemedi: {e}")

        try:
            conn = get_connection()
            c = conn.cursor()
            c.execute("DELETE FROM leaves WHERE user_id=?", (personnel_id,))
            c.execute("DELETE FROM users WHERE id=? AND rol='personel'", (personnel_id,))
            conn.commit()
            messagebox.showinfo("Başarılı", "Personel, izin geçmişi ve ilişkili tüm dökümanlar başarıyla temizlendi.")
            self.refresh_current_view()
        except Exception as e:
            messagebox.showerror("Hata", f"Personel silinirken veritabanı hatası oluştu: {str(e)}")
        finally:
            conn.close()

    # ---------------------------------------------------------
    # 3. İZİN TALEPLERİ SAYFASI
    # ---------------------------------------------------------
    def show_leaves(self):
        self.current_view = "leaves"
        self.clear_main_frame()
        title = ctk.CTkLabel(self.main_frame, text="İzin Talepleri", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, sticky="w", pady=(0, 20))

        frame_btns = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        frame_btns.grid(row=1, column=0, sticky="ew")
        
        ctk.CTkButton(frame_btns, text="Seçileni Onayla ✔", fg_color="#28a745", hover_color="#218838", font=ctk.CTkFont(weight="bold"), command=self.approve_leave).pack(side="left", padx=(0, 10))
        ctk.CTkButton(frame_btns, text="Seçileni Reddet ✖", fg_color="#dc3545", hover_color="#c82333", font=ctk.CTkFont(weight="bold"), command=self.reject_leave).pack(side="left", padx=(0, 10))

        btn_delete_selected = ctk.CTkButton(
            frame_btns, 
            text="Seçileni Sil", 
            fg_color="#6c757d", 
            hover_color="#5a6268", 
            font=ctk.CTkFont(weight="bold"), 
            command=self.delete_selected_leave
        )
        btn_delete_selected.pack(side="left", padx=(0, 10))

        btn_clear_history = ctk.CTkButton(
            frame_btns, 
            text="Bekleyenler Dışındakileri Sil", 
            fg_color="#dc3545", 
            hover_color="#c82333", 
            font=ctk.CTkFont(weight="bold"), 
            command=self.clear_leave_history
        )
        btn_clear_history.pack(side="left", padx=(0, 10))

        self.btn_view_report = ctk.CTkButton(
            frame_btns, 
            text="📄 Raporu Görüntüle", 
            fg_color="#1f538d", 
            hover_color="#14375e", 
            font=ctk.CTkFont(weight="bold"), 
            command=self.open_pdf_report
        )
        self.btn_view_report.pack(side="left")

        tree_frame = ctk.CTkFrame(self.main_frame)
        tree_frame.grid(row=2, column=0, sticky="nsew", pady=10)
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        columns = ("id", "isim", "tur", "baslangic", "bitis", "gun", "aciklama", "durum")
        self.tree_leaves = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
        self.tree_leaves.tag_configure("approved", background="#dff5e8", foreground="#14532d")
        self.tree_leaves.tag_configure("pending", background="#fff4d6", foreground="#7c4a03")
        self.tree_leaves.tag_configure("rejected", background="#fde2e2", foreground="#7f1d1d")
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_leaves.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree_leaves.xview)
        self.tree_leaves.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_leaves.heading("id", text="ID")
        self.tree_leaves.heading("isim", text="Personel Adı") 
        self.tree_leaves.heading("tur", text="Tür")
        self.tree_leaves.heading("baslangic", text="Başlangıç")
        self.tree_leaves.heading("bitis", text="Bitiş")
        self.tree_leaves.heading("gun", text="Süre (İş Günü)")
        self.tree_leaves.heading("aciklama", text="Açıklama")
        self.tree_leaves.heading("durum", text="Durum")
        
        self.tree_leaves.column("id", width=50, stretch=False, minwidth=50, anchor="center")
        self.tree_leaves.column("isim", width=150, stretch=False, minwidth=100) 
        self.tree_leaves.column("tur", width=120, stretch=False, minwidth=100)
        self.tree_leaves.column("baslangic", width=100, stretch=False, minwidth=100)
        self.tree_leaves.column("bitis", width=100, stretch=False, minwidth=100)
        self.tree_leaves.column("gun", width=100, stretch=False, minwidth=80, anchor="center")
        self.tree_leaves.column("aciklama", width=300, stretch=False, minwidth=150)
        self.tree_leaves.column("durum", width=100, stretch=False, minwidth=100)
        
        self.tree_leaves.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.load_leaves_data()

    def load_leaves_data(self):
        if not hasattr(self, "tree_leaves") or not self.tree_leaves.winfo_exists():
            return

        for item in self.tree_leaves.get_children():
            self.tree_leaves.delete(item)
        conn = get_connection()
        c = conn.cursor()
        
        c.execute("""
            SELECT l.id, u.ad_soyad, l.izin_turu, l.baslangic_tarihi, l.bitis_tarihi, l.kabul_edilen_gun, l.aciklama, l.durum, l.dosya_yolu 
            FROM leaves l 
            JOIN users u ON l.user_id = u.id 
            ORDER BY l.id DESC
        """)
        
        self.rapor_yollari_hafiza = {} 
        
        for row in c.fetchall():
            status = row[7]
            leave_id = row[0]
            tag = "pending"
            if status == "Onaylandi":
                tag = "approved"
            elif status == "Reddedildi":
                tag = "rejected"
                
            self.rapor_yollari_hafiza[str(leave_id)] = row[8]
            
            bas_obj = datetime.strptime(row[3], "%Y-%m-%d").date()
            bit_obj = datetime.strptime(row[4], "%Y-%m-%d").date()
            
            gosterim_baslangic = bas_obj.strftime("%d/%m/%Y")
            gosterim_bitis = bit_obj.strftime("%d/%m/%Y")
            
            display_row = (row[0], row[1], row[2], gosterim_baslangic, gosterim_bitis, row[5], row[6], format_leave_status(status))
            self.tree_leaves.insert("", "end", values=display_row, tags=(tag,))
        conn.close()

    def delete_selected_leave(self):
        selected = self.tree_leaves.focus()
        if not selected: return
        item = self.tree_leaves.item(selected)
        leave_id, status = item["values"][0], item["values"][7]
        if status == "Bekliyor": return
        if not messagebox.askyesno("Talebi Sil", "Seçili izin kaydı sistemden tamamen kaldırılacaktır. Onaylıyor musunuz?"): return
        conn = get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM leaves WHERE id=?", (leave_id,))
        conn.commit()
        conn.close()
        self.refresh_current_view()

    def clear_leave_history(self):
        if not messagebox.askyesno("Geçmişi Temizle", "Bekleyen aktif talepler korunacaktır.\nOnaylanmış ve reddedilmiş tüm izin geçmişi silinsin mi?"): return
        conn = get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM leaves WHERE durum != 'Bekliyor'")
        conn.commit()
        conn.close()
        self.refresh_current_view()

    # ==================== RAPOR GÖRÜNTÜLEME OPERASYONU (DÜZELTİLDİ) ====================
    def open_pdf_report(self):
        selected = self.tree_leaves.focus()
        if not selected: return
        item = self.tree_leaves.item(selected)
        leave_id = str(item['values'][0]) 
        pdf_adresi = self.rapor_yollari_hafiza.get(leave_id)
        
        if not pdf_adresi or pdf_adresi == "None" or pdf_adresi.strip() == "":
            messagebox.showwarning("Döküman Yok", "Bu izin talebine ait sisteme yüklenmiş herhangi bir sağlık raporu belgesi (PDF) bulunmamaktadır.")
            return
            
        # Göreli yolu proje diziniyle birleştirip tam yolu elde ediyoruz
        tam_yol = os.path.join(proje_dizini, pdf_adresi)
        if os.path.exists(tam_yol):
            try: 
                webbrowser.open(os.path.abspath(tam_yol))
            except Exception as e: 
                messagebox.showerror("Hata", f"Rapor dökümanı açılırken teknik bir sorun oluştu: {e}")
        else: 
            messagebox.showerror("Hata", f"Kayıtlı sağlık raporu dosyası diskte bulunamadı.\nAranan Yol: {tam_yol}")

    def approve_leave(self):
        selected = self.tree_leaves.focus()
        if not selected: return
        item = self.tree_leaves.item(selected)
        leave_id, user_name, leave_type, _, _, days, aciklama, status = item['values']
        if status != 'Bekliyor': return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT durum, izin_turu, user_id, kabul_edilen_gun FROM leaves WHERE id=?", (leave_id,))
        db_leave = c.fetchone()
        if not db_leave or db_leave[0] != 'Bekliyor':
            conn.close()
            return
        db_status, db_leave_type, db_user_id, db_days = db_leave
        if is_annual_leave_type(db_leave_type):
            c.execute("SELECT kalan_izin FROM users WHERE id=?", (db_user_id,))
            user_balance = c.fetchone()
            if db_days > user_balance[0]:
                conn.close()
                messagebox.showerror("Bakiye Yetersiz", f"Personelin kalan yıllık izni yetersiz.")
                return
        c.execute("UPDATE leaves SET durum='Onaylandi' WHERE id=?", (leave_id,))
        if is_annual_leave_type(db_leave_type):
            c.execute("UPDATE users SET kalan_izin = kalan_izin - ?, kullanilan_izin = kullanilan_izin + ? WHERE id=?", (db_days, db_days, db_user_id))
        conn.commit()
        conn.close()
        self.refresh_current_view()

    def reject_leave(self):
        selected = self.tree_leaves.focus()
        if not selected:
            messagebox.showinfo("Bilgi", "Lütfen reddedilecek talebi seçin.")
            return
        item = self.tree_leaves.item(selected)
        leave_id, status = item['values'][0], item['values'][7]
        if status != 'Bekliyor':
            messagebox.showwarning("Uyarı", "Sadece 'Bekliyor' statüsündeki talepler reddedilebilir.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT durum FROM leaves WHERE id=?", (leave_id,))
        db_leave = c.fetchone()
        if not db_leave or db_leave[0] != 'Bekliyor':
            conn.close()
            messagebox.showwarning("Uyarı", "Bu talep artık bekleyen durumda değil.")
            return
        conn.close()

        reject_window = ctk.CTkToplevel(self)
        reject_window.title("İptal/Red Gerekçesi")
        reject_window.geometry("400x220")
        reject_window.resizable(False, False)
        reject_window.grab_set()

        ctk.CTkLabel(
            reject_window, 
            text="Personel İçin Red Nedenini Yazın (İsteğe Bağlı):", 
            font=ctk.CTkFont(weight="bold")
        ).pack(pady=(20, 5), padx=20, anchor="w")

        ent_reason = ctk.CTkEntry(reject_window, placeholder_text="Örn: Operasyonel yoğunluk nedeniyle...", width=360)
        ent_reason.pack(pady=10, padx=20, fill="x")

        def confirm_rejection():
            reason_text = ent_reason.get().strip()
            if not reason_text:
                reason_text = "Yönetici tarafından gerekçe belirtilmeden reddedildi."

            db_conn = get_connection()
            db_c = db_conn.cursor()
            try:
                db_c.execute("UPDATE leaves SET durum='Reddedildi', red_nedeni=? WHERE id=?", (reason_text, leave_id))
                db_conn.commit()
                messagebox.showinfo("Başarılı", "İzin talebi gerekçesiyle birlikte reddedildi.")
                reject_window.destroy()
                self.load_leaves_data()  
            except Exception as e:
                messagebox.showerror("Hata", f"Veritabanı güncellenirken hata oluştu: {e}")
            finally:
                db_conn.close()

        btn_confirm = ctk.CTkButton(
            reject_window, 
            text="Talebi Reddet ✖", 
            fg_color="#dc3545", 
            hover_color="#c82333", 
            font=ctk.CTkFont(weight="bold"),
            command=confirm_rejection
        )
        btn_confirm.pack(pady=15, padx=20, fill="x")

    # ---------------------------------------------------------
    # 4. PERSONEL İZİN GEÇMİŞİ ARAMA VE SORGULAMA EKRANI
    # ---------------------------------------------------------
    def show_search_history(self):
        """Yöneticinin personel adına göre arama yapıp aktif ve geçmiş izinleri göreceği ekran."""
        self.current_view = "search_history"
        self.clear_main_frame()
        
        self.main_frame.grid_rowconfigure(1, weight=0)
        self.main_frame.grid_rowconfigure(2, weight=1)

        title = ctk.CTkLabel(self.main_frame, text="Personel İzin Geçmişi Sorgulama", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, sticky="w", pady=(0, 15))

        search_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        search_frame.grid(row=1, column=0, sticky="ew", pady=(0, 15))

        self.ent_search_name = ctk.CTkEntry(search_frame, placeholder_text="Personel Adı veya Kullanıcı Adı giriniz...", width=320, height=35)
        self.ent_search_name.pack(side="left", padx=(0, 10))
        self.ent_search_name.bind("<Return>", lambda event: self.execute_personnel_search())

        btn_search = ctk.CTkButton(search_frame, text="🔍 Sorgula", font=ctk.CTkFont(weight="bold"), width=120, height=35, command=self.execute_personnel_search)
        btn_search.pack(side="left")

        # --- ARATILAN KISIM İÇİN YENİ RAPOR GÖRÜNTÜLEME BUTONU ---
        self.btn_view_report_search = ctk.CTkButton(
            search_frame, 
            text="📄 Raporu Görüntüle", 
            font=ctk.CTkFont(weight="bold"), 
            fg_color="#1f538d", 
            hover_color="#14375e",
            width=150, 
            height=35, 
            command=self.open_pdf_report_from_search
        )
        self.btn_view_report_search.pack(side="left", padx=10)

        self.results_container = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.results_container.grid(row=2, column=0, sticky="nsew")
        self.results_container.grid_columnconfigure(0, weight=1)
        self.results_container.grid_rowconfigure(1, weight=1)
        self.results_container.grid_rowconfigure(3, weight=2)

        lbl_active_title = ctk.CTkLabel(self.results_container, text="🟢 Aktif / Şu An Kullanılmakta Olan İzinler", font=ctk.CTkFont(size=14, weight="bold"), text_color="#28a745")
        lbl_active_title.grid(row=0, column=0, sticky="w", pady=(5, 2))

        active_tree_frame = ctk.CTkFrame(self.results_container)
        active_tree_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 15))
        active_tree_frame.grid_columnconfigure(0, weight=1)
        active_tree_frame.grid_rowconfigure(0, weight=1)

        columns = ("tur", "baslangic", "bitis", "gun", "aciklama")
        self.tree_active_history = ttk.Treeview(active_tree_frame, columns=columns, show="headings", height=3)
        self.tree_active_history.heading("tur", text="İzin Türü")
        self.tree_active_history.heading("baslangic", text="Başlangıç")
        self.tree_active_history.heading("bitis", text="Bitiş")
        self.tree_active_history.heading("gun", text="Süre (Gün)")
        self.tree_active_history.heading("aciklama", text="Açıklama")
        
        self.tree_active_history.column("tur", width=150, stretch=False)
        self.tree_active_history.column("baslangic", width=110, stretch=False, anchor="center")
        self.tree_active_history.column("bitis", width=110, stretch=False, anchor="center")
        self.tree_active_history.column("gun", width=80, stretch=False, anchor="center")
        self.tree_active_history.column("aciklama", width=400, stretch=True)
        self.tree_active_history.grid(row=0, column=0, sticky="nsew")

        lbl_past_title = ctk.CTkLabel(self.results_container, text="⚫ Geçmiş İzin Kronolojisi ve Reddedilen Talepler", font=ctk.CTkFont(size=14, weight="bold"), text_color="gray")
        lbl_past_title.grid(row=2, column=0, sticky="w", pady=(5, 2))

        past_tree_frame = ctk.CTkFrame(self.results_container)
        past_tree_frame.grid(row=3, column=0, sticky="nsew")
        past_tree_frame.grid_columnconfigure(0, weight=1)
        past_tree_frame.grid_rowconfigure(0, weight=1)

        columns_past = ("tur", "baslangic", "bitis", "gun", "durum", "aciklama")
        self.tree_past_history = ttk.Treeview(past_tree_frame, columns=columns_past, show="headings", height=8)
        self.tree_past_history.tag_configure("approved_past", background="#f4fbf7", foreground="#14532d")
        self.tree_past_history.tag_configure("rejected_past", background="#fde2e2", foreground="#7f1d1d")
        
        self.tree_past_history.heading("tur", text="İzin Türü")
        self.tree_past_history.heading("baslangic", text="Başlangıç")
        self.tree_past_history.heading("bitis", text="Bitiş")
        self.tree_past_history.heading("gun", text="Süre (Gün)")
        self.tree_past_history.heading("durum", text="Durum")
        self.tree_past_history.heading("aciklama", text="Açıklama / Red Nedeni")
        
        self.tree_past_history.column("tur", width=150, stretch=False)
        self.tree_past_history.column("baslangic", width=110, stretch=False, anchor="center")
        self.tree_past_history.column("bitis", width=110, stretch=False, anchor="center")
        self.tree_past_history.column("gun", width=80, stretch=False, anchor="center")
        self.tree_past_history.column("durum", width=100, stretch=False, anchor="center")
        self.tree_past_history.column("aciklama", width=350, stretch=True)
        
        vsb_past = ttk.Scrollbar(past_tree_frame, orient="vertical", command=self.tree_past_history.yview)
        self.tree_past_history.configure(yscrollcommand=vsb_past.set)
        
        self.tree_past_history.grid(row=0, column=0, sticky="nsew")
        vsb_past.grid(row=0, column=1, sticky="ns")

    def execute_personnel_search(self):
        """Arama girdisine göre veritabanını tarar, çakışmaları engeller ve tabloları besler."""
        search_query = self.ent_search_name.get().strip()
        if not search_query:
            messagebox.showinfo("Bilgi", "Lütfen sorgulama yapmak için personel adı veya kullanıcı adı girin.")
            return

        for item in self.tree_active_history.get_children():
            self.tree_active_history.delete(item)
        for item in self.tree_past_history.get_children():
            self.tree_past_history.delete(item)

        conn = get_connection()
        c = conn.cursor()
        
        # 1. KADEME: Tam eşleşen kullanıcı adı var mı? (Nokta atışı arama)
        c.execute("SELECT id, ad_soyad, kullanici_adi FROM users WHERE rol='personel' AND kullanici_adi = ?", (search_query,))
        personnel_matches = c.fetchall()
        
        # 2. KADEME: Kullanıcı adı eşleşmediyse isme göre (LIKE ile) ara
        if not personnel_matches:
            c.execute("SELECT id, ad_soyad, kullanici_adi FROM users WHERE rol='personel' AND ad_soyad LIKE ?", (f"%{search_query}%",))
            personnel_matches = c.fetchall()
        
        if not personnel_matches:
            conn.close()
            messagebox.showwarning("Bulunamadı", f"'{search_query}' kriterine uygun personel kaydı bulunamadı.")
            return
            
        # ÇAKIŞMA KORUMASI: Eğer isme göre aratıldıysa ve sistemde aynı isimde birden fazla kişi varsa uyar
        if len(personnel_matches) > 1:
            personel_listesi = "\n".join([f"- {p[1]} (Kullanıcı Adı: {p[2]})" for p in personnel_matches])
            messagebox.showinfo(
                "Birden Fazla Eşleşme Bulundu", 
                f"Sistemde aynı isimde birden fazla personel bulundu:\n\n{personel_listesi}\n\n"
                f"Lütfen ayırt etmek için personelin 'Kullanıcı Adı'nı doğrudan arama kutusuna yazınız."
            )
            conn.close()
            return
            
        selected_target_id = personnel_matches[0][0]
        target_real_name = personnel_matches[0][1]
        target_username = personnel_matches[0][2]
        
        self.ent_search_name.delete(0, "end")
        self.ent_search_name.insert(0, f"{target_real_name} ({target_username})")
        
        today_iso = datetime.now().strftime("%Y-%m-%d")
        
        # SQL Sorgusuna id ve dosya_yolu bilgilerini dahil ettik
        c.execute("""
            SELECT l.izin_turu, l.baslangic_tarihi, l.bitis_tarihi, l.kabul_edilen_gun, l.aciklama, l.durum, l.dosya_yolu, l.id 
            FROM leaves l
            WHERE l.user_id = ?
            ORDER BY l.baslangic_tarihi DESC
        """, (selected_target_id,))
        
        tum_izinler = c.fetchall()
        
        self.search_rapor_yollari_hafiza = {}
        
        for row in tum_izinler:
            izin_turu, bas_tarih, bit_tarih, gun, aciklama, durum, dosya_yolu, leave_id = row
            
            try:
                b_obj = datetime.strptime(bas_tarih, "%Y-%m-%d").date().strftime("%d/%m/%Y")
                bit_obj = datetime.strptime(bit_tarih, "%Y-%m-%d").date().strftime("%d/%m/%Y")
            except:
                b_obj = bas_tarih
                bit_obj = bit_tarih
                
            status_text = format_leave_status(durum)
            
            # Her bir izin ID'sine ait dosya yolunu hafızaya alıyoruz
            self.search_rapor_yollari_hafiza[str(leave_id)] = dosya_yolu
            
            # 1. AKTİF VEYA GELECEKTEKİ İZİNLER
            if durum == 'Onaylandi' and bit_tarih >= today_iso:
                # Satır değerlerinin en sonuna gizli leave_id bilgisini ekledik
                self.tree_active_history.insert("", "end", values=(izin_turu, b_obj, bit_obj, gun, aciklama, leave_id))
            
            # 2. GEÇMİŞ, REDDEDİLEN VEYA BEKLEYEN İZİNLER
            else:
                tag = "approved_past" if durum == "Onaylandi" else "rejected_past"
                # Satır değerlerinin en sonuna gizli leave_id bilgisini ekledik
                self.tree_past_history.insert("", "end", values=(izin_turu, b_obj, bit_obj, gun, status_text, aciklama, leave_id), tags=(tag,))
                
        conn.close()

    # ==================== ARAMA SEKMESİ RAPOR GÖRÜNTÜLEME OPERASYONU (DÜZELTİLDİ) ====================
    def open_pdf_report_from_search(self):
        """Arama geçmişi ekranındaki aktif veya geçmiş tablodan seçilen satırın raporunu açar."""
        selected_active = self.tree_active_history.focus()
        item = None
        leave_id = None

        if selected_active:
            item = self.tree_active_history.item(selected_active)
            leave_id = str(item['values'][5])
        else:
            selected_past = self.tree_past_history.focus()
            if selected_past:
                item = self.tree_past_history.item(selected_past)
                leave_id = str(item['values'][6])

        if not item:
            messagebox.showinfo("Bilgi", "Lütfen raporunu açmak istediğiniz izin satırına tıklayın.")
            return

        pdf_adresi = self.search_rapor_yollari_hafiza.get(leave_id)
        if not pdf_adresi or pdf_adresi == "None" or pdf_adresi.strip() == "":
            messagebox.showwarning("Döküman Yok", "Bu izin talebine ait sisteme yüklenmiş herhangi bir sağlık raporu belgesi (PDF) bulunmamaktadır.")
            return

        # Göreli yolu proje diziniyle birleştirip tam yolu elde ediyoruz
        tam_yol = os.path.join(proje_dizini, pdf_adresi)
        if os.path.exists(tam_yol):
            try: 
                webbrowser.open(os.path.abspath(tam_yol))
            except Exception as e: 
                messagebox.showerror("Hata", f"Rapor dökümanı açılırken teknik bir sorun oluştu: {e}")
        else: 
            messagebox.showerror("Hata", f"Kayıtlı sağlık raporu dosyası diskte bulunamadı.\nAranan Yol: {tam_yol}")

    def admin_tarih_formatla(self, entry, event):
        if event.keysym == "Backspace": return
        current_text = entry.get().replace("/", "")
        formatted_text = ""
        digits = "".join([c for c in current_text if c.isdigit()])[:8]
        if len(digits) > 4: formatted_text = f"{digits[:2]}/{digits[2:4]}/{digits[4:]}"
        elif len(digits) > 2: formatted_text = f"{digits[:2]}/{digits[2:]}"
        else: formatted_text = digits
        entry.delete(0, "end")
        entry.insert(0, formatted_text)