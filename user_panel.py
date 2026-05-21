import customtkinter as ctk
import os
import shutil
import sys
from PIL import Image, ImageDraw, ImageOps
from tkinter import ttk, messagebox, filedialog
from database import get_connection
from utils import calculate_leave_days, count_weekend_days, format_display_date, format_leave_status, is_annual_leave_type, parse_display_date
from datetime import datetime

# --- .EXE PAKETİ İÇİN DİNAMİK KLASÖR YOLU AYARI ---
if getattr(sys, 'frozen', False):
    proje_dizini = os.path.dirname(sys.executable)
else:
    proje_dizini = os.path.dirname(os.path.abspath(__file__))

class UserPanel(ctk.CTkToplevel):
    def __init__(self, parent, user_id, user_name):
        super().__init__(parent)
        self.parent = parent
        self.user_id = user_id
        self.user_name = user_name
        
        self.title("İzinPort - Personel Paneli")
        self.geometry("900x600")
        self.minsize(900, 600)
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.create_sidebar()
        self.create_main_frame()
        self.current_view = "dashboard"
        self.show_dashboard()

    def on_closing(self):
        self.destroy()
        self.parent.destroy()

    def make_circle_image(self, image_path, size=(110, 110)):
        """Hangi çözünürlükte olursa olsun personelin resmini tam yuvarlak formata zorlar."""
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
        """Profil fotoğrafı atanmamış personeller için şık yuvarlak silüet üretir."""
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((0, 0) + size, fill=(71, 85, 105, 255))
        draw.ellipse((40, 25, 70, 55), fill=(241, 245, 249, 255))
        draw.chord((20, 60, 90, 120), start=180, end=360, fill=(241, 245, 249, 255))
        return img

    def create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        logo_path = os.path.join(proje_dizini, "logo.png")
        if os.path.exists(logo_path):
            self.logo_image = ctk.CTkImage(light_image=Image.open(logo_path),
                                           dark_image=Image.open(logo_path),
                                           size=(160, 106))
            self.logo_img_label = ctk.CTkLabel(self.sidebar_frame, image=self.logo_image, text="")
            self.logo_img_label.grid(row=0, column=0, padx=20, pady=(30, 5))

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="İzinPort Personel", font=ctk.CTkFont(size=18, weight="bold"))
        self.logo_label.grid(row=1, column=0, padx=20, pady=(0, 20))

        self.btn_dash = ctk.CTkButton(self.sidebar_frame, text="📊 Dashboard", command=self.show_dashboard)
        self.btn_dash.grid(row=2, column=0, padx=20, pady=10)

        self.btn_request = ctk.CTkButton(self.sidebar_frame, text="✉️ Yeni İzin İste", command=self.show_leave_request_form)
        self.btn_request.grid(row=3, column=0, padx=20, pady=10)

        self.btn_history = ctk.CTkButton(self.sidebar_frame, text="🕒 İzin Geçmişim", command=self.show_history)
        self.btn_history.grid(row=4, column=0, padx=20, pady=10)

        self.btn_logout = ctk.CTkButton(self.sidebar_frame, text="Çıkış Yap", fg_color="transparent", border_width=2, text_color=("gray10", "#DCE4EE"), command=self.logout)
        self.btn_logout.grid(row=6, column=0, padx=20, pady=20)

    def create_main_frame(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(2, weight=1)

    def clear_main_frame(self):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

    def logout(self):
        self.destroy()
        self.parent.deiconify()
        self.parent.entry_password.delete(0, 'end')

    # --- 1. DASHBOARD ---
    def show_dashboard(self):
        self.current_view = "dashboard"
        self.clear_main_frame()
        
        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("SELECT toplam_izin_hakki, kullanilan_izin, kalan_izin, ise_giris_tarihi, profil_foto FROM users WHERE id=?", (self.user_id,))
        toplam, kullanilan, kalan, ise_giris, db_foto_yolu = pointer.fetchone()
        
        pointer.execute("SELECT COUNT(*) FROM leaves WHERE user_id=? AND durum='Bekliyor'", (self.user_id,))
        bekleyen = pointer.fetchone()[0]
        conn.close()

        try:
            tarih_obj = datetime.strptime(ise_giris, "%Y-%m-%d").date()
            giris_tarihi_str = tarih_obj.strftime("%d/%m/%Y")
        except Exception:
            giris_tarihi_str = ise_giris

        hour = datetime.now().hour
        greeting = "Günaydın" if 5 <= hour < 12 else "İyi Günler" if 12 <= hour < 18 else "İyi Akşamlar"
        
        header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        title = ctk.CTkLabel(header_frame, text=f"{greeting}, {self.user_name}", font=ctk.CTkFont(size=32, weight="bold"))
        title.pack(side="left", anchor="w")
        
        top_profile_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        top_profile_frame.pack(side="right", anchor="e")

        text_info_frame = ctk.CTkFrame(top_profile_frame, fg_color="transparent")
        text_info_frame.pack(side="left", padx=(0, 12), anchor="e")

        lbl_top_name = ctk.CTkLabel(text_info_frame, text=self.user_name.upper(), font=ctk.CTkFont(size=14, weight="bold"))
        lbl_top_name.pack(anchor="e")

        lbl_top_date = ctk.CTkLabel(text_info_frame, text=f"Giriş: {giris_tarihi_str}", font=ctk.CTkFont(size=11), text_color="gray")
        lbl_top_date.pack(anchor="e")

        top_avatar_size = (42, 42)
        top_foto_yuklendi = False
        if db_foto_yolu:
            tam_foto_yolu = os.path.join(proje_dizini, db_foto_yolu)
            if os.path.exists(tam_foto_yolu):
                try:
                    circle_pil_top = self.make_circle_image(tam_foto_yolu, size=top_avatar_size)
                    if circle_pil_top:
                        img_obj_top = ctk.CTkImage(light_image=circle_pil_top, dark_image=circle_pil_top, size=top_avatar_size)
                        lbl_top_avatar = ctk.CTkLabel(top_profile_frame, image=img_obj_top, text="")
                        lbl_top_avatar.pack(side="right", anchor="center")
                        top_foto_yuklendi = True
                except Exception:
                    top_foto_yuklendi = False

        if not top_foto_yuklendi:
            default_pil_top = self.get_default_avatar(size=top_avatar_size)
            default_img_top = ctk.CTkImage(light_image=default_pil_top, dark_image=default_pil_top, size=top_avatar_size)
            lbl_top_avatar = ctk.CTkLabel(top_profile_frame, image=default_img_top, text="")
            lbl_top_avatar.pack(side="right", anchor="center")

        usage_frame = ctk.CTkFrame(self.main_frame)
        usage_frame.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        
        ctk.CTkLabel(usage_frame, text="Yıllık İzin Kullanım Durumu", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 5), padx=20, anchor="w")
        
        progress_container = ctk.CTkFrame(usage_frame, height=25, fg_color="#34495e")
        progress_container.pack(fill="x", padx=20, pady=(5, 10))
        progress_container.pack_propagate(False)
        
        usage_ratio = (kullanilan / toplam) if toplam > 0 else 0
        progress_bar = ctk.CTkFrame(progress_container, height=25, fg_color="#3498db", width=1)
        progress_bar.pack(side="left")
        progress_bar.place(relx=0, rely=0, relwidth=usage_ratio, relheight=1)
        
        ctk.CTkLabel(usage_frame, text=f"Toplam {toplam} gün yıllık izin hakkınızın {kullanilan} gününü kullandınız. {kalan} gün yıllık izniniz kaldı.", font=ctk.CTkFont(size=13)).pack(pady=(0, 15), padx=20, anchor="w")

        stats_row = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        stats_row.grid(row=2, column=0, sticky="ew")
        stats_row.grid_columnconfigure((0,1,2), weight=1)

        self._create_stat_card(stats_row, "📅 Toplam Yıllık İzin", f"{toplam} Gün", 0, "#1f6aa5")
        self._create_stat_row_card(stats_row, "✅ Kullanılan Yıllık İzin", f"{kullanilan} Gün", 1, "#27ae60")
        
        kalan_color = "#2ecc71" if kalan > 5 else "#e74c3c"
        self._create_stat_row_card(stats_row, "⏳ Kalan Yıllık İzin", f"{kalan} Gün", 2, kalan_color)

        lower_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        lower_frame.grid(row=3, column=0, sticky="nsew", pady=20)
        lower_frame.grid_columnconfigure(0, weight=2)
        lower_frame.grid_columnconfigure(1, weight=1)

        recent_frame = ctk.CTkFrame(lower_frame)
        recent_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        ctk.CTkLabel(recent_frame, text="Son Taleplerim", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=10, padx=15, anchor="w")
        
        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("SELECT izin_turu, baslangic_tarihi, durum FROM leaves WHERE user_id=? ORDER BY id DESC LIMIT 3", (self.user_id,))
        recent_data = pointer.fetchall()
        conn.close()
        
        if not recent_data:
            ctk.CTkLabel(recent_frame, text="Henüz bir talebiniz bulunmuyor.", text_color="gray").pack(pady=20)
        else:
            for tur, bas, durum in recent_data:
                item_f = ctk.CTkFrame(recent_frame, fg_color="transparent")
                item_f.pack(fill="x", padx=15, pady=5)
                
                icon = "🟡" if durum == "Bekliyor" else "🟢" if durum == "Onaylandi" else "🔴"
                ctk.CTkLabel(item_f, text=f"{icon} {tur} ({format_display_date(bas)})").pack(side="left")
                ctk.CTkLabel(item_f, text=format_leave_status(durum), font=ctk.CTkFont(weight="bold")).pack(side="right")
                ctk.CTkFrame(recent_frame, height=1, fg_color="gray30").pack(fill="x", padx=15)

        action_card = ctk.CTkFrame(lower_frame, fg_color="#1f6aa5")
        action_card.grid(row=0, column=1, sticky="nsew")
        
        ctk.CTkLabel(action_card, text="İzne mi ihtiyacın var?", font=ctk.CTkFont(size=16, weight="bold"), text_color="white").pack(pady=(20, 5))
        ctk.CTkLabel(action_card, text="Hemen yeni bir talep\noluşturabilirsin.", font=ctk.CTkFont(size=12), text_color="white").pack(pady=5)
        
        ctk.CTkButton(action_card, text="İzin İste", fg_color="white", text_color="#1f6aa5", hover_color="#ecf0f1", font=ctk.CTkFont(weight="bold"), command=self.show_leave_request_form).pack(pady=20, padx=20, fill="x")

        if bekleyen > 0:
            lbl_warn = ctk.CTkLabel(self.main_frame, text=f"ℹ️ {bekleyen} adet talebiniz yönetici onayında beklemektedir.", text_color="#e67e22", font=ctk.CTkFont(size=12, slant="italic"))
            lbl_warn.grid(row=4, column=0, sticky="w")

    def _create_stat_row_card(self, parent, title, value, col, color):
        card = ctk.CTkFrame(parent)
        card.grid(row=0, column=col, padx=5, sticky="ew")
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=13), wraplength=170, justify="center").pack(pady=(15, 5), padx=10)
        ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=24, weight="bold"), text_color=color).pack(pady=(0, 15))

    def _create_stat_card(self, parent, title, value, col, color):
        self._create_stat_row_card(parent, title, value, col, color)

    # --- 2. YENİ İZİN İSTE ---
    def show_leave_request_form(self):
        self.current_view = "request"
        self.clear_main_frame()
        
        title = ctk.CTkLabel(self.main_frame, text="Yeni İzin İste", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 20))

        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("SELECT kalan_izin, profil_foto FROM users WHERE id=?", (self.user_id,))
        kalan_izin_gun, db_foto_yolu = pointer.fetchone()
        conn.close()

        container_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        container_frame.grid(row=1, column=0, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        container_frame.grid_columnconfigure(0, weight=55)
        container_frame.grid_columnconfigure(1, weight=45)

        form_frame = ctk.CTkFrame(container_frame, corner_radius=15)
        form_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 15))

        ctk.CTkLabel(form_frame, text="İzin Türü", font=ctk.CTkFont(weight="bold")).pack(pady=(20, 2), padx=25, anchor="w")
        self.cmb_type = ctk.CTkComboBox(form_frame, values=["Yıllık İzin", "Mazeret İzni", "Rapor"], width=320)
        self.cmb_type.pack(pady=(0, 10), padx=25, fill="x")
        self.cmb_type.configure(command=self.izin_turu_kontrol)

        ctk.CTkLabel(form_frame, text="Başlangıç Tarihi (GG/AA/YYYY)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=25, anchor="w")
        self.ent_start = ctk.CTkEntry(form_frame, placeholder_text="Örn: 01/06/2026", width=320)
        self.ent_start.pack(pady=(0, 10), padx=25, fill="x")

        ctk.CTkLabel(form_frame, text="Bitiş Tarihi (GG/AA/YYYY)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=25, anchor="w")
        self.ent_end = ctk.CTkEntry(form_frame, placeholder_text="Örn: 05/06/2026", width=320)
        self.ent_end.pack(pady=(0, 10), padx=25, fill="x")

        self.ent_start.bind("<KeyRelease>", lambda event: self.tarih_formatla(self.ent_start, event))
        self.ent_end.bind("<KeyRelease>", lambda event: self.tarih_formatla(self.ent_end, event))

        ctk.CTkLabel(form_frame, text="Açıklama", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2), padx=25, anchor="w")
        self.ent_desc = ctk.CTkEntry(form_frame, width=320)
        self.ent_desc.pack(pady=(0, 15), padx=25, fill="x")

        self.rapor_yukle_btn = ctk.CTkButton(
            form_frame, 
            text="Sağlık Raporu Yükle (PDF)", 
            command=self.pdf_sec,
            width=320,
            fg_color="#1f538d",
            hover_color="#14375e"
        )
        self.dosya_adi_lbl = ctk.CTkLabel(form_frame, text="Dosya seçilmedi", text_color="gray")
        self.kaydedilecek_dosya_yolu = None

        self.btn_submit = ctk.CTkButton(form_frame, text="Talebi Gönder ✔", height=40, font=ctk.CTkFont(size=14, weight="bold"), command=self.submit_leave_request)
        self.btn_submit.pack(pady=(20, 25), padx=25, fill="x")

        profile_card = ctk.CTkFrame(container_frame, corner_radius=15, fg_color=("#f2f4f7", "#1e293b"))
        profile_card.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        profile_card.grid_columnconfigure(0, weight=1)

        foto_yuklendi = False
        if db_foto_yolu:
            tam_foto_yolu = os.path.join(proje_dizini, db_foto_yolu)
            if os.path.exists(tam_foto_yolu):
                try:
                    circle_pil = self.make_circle_image(tam_foto_yolu)
                    if circle_pil:
                        img_obj = ctk.CTkImage(light_image=circle_pil, dark_image=circle_pil, size=(110, 110))
                        self.lbl_avatar_img_user = ctk.CTkLabel(profile_card, image=img_obj, text="")
                        foto_yuklendi = True
                except Exception:
                    foto_yuklendi = False

        if not foto_yuklendi:
            default_pil = self.get_default_avatar()
            default_img = ctk.CTkImage(light_image=default_pil, dark_image=default_pil, size=(110, 110))
            self.lbl_avatar_img_user = ctk.CTkLabel(profile_card, image=default_img, text="")

        self.lbl_avatar_img_user.pack(pady=(35, 10))

        lbl_name = ctk.CTkLabel(profile_card, text=self.user_name.upper(), font=ctk.CTkFont(size=20, weight="bold"))
        lbl_name.pack(pady=5)
        
        lbl_role = ctk.CTkLabel(profile_card, text="Şirket Personeli", font=ctk.CTkFont(size=12, slant="italic"), text_color="gray")
        lbl_role.pack(pady=(0, 25))

        counter_border = ctk.CTkFrame(profile_card, width=180, height=180, corner_radius=90, fg_color="#1f6aa5")
        counter_border.pack(pady=10)
        counter_border.pack_propagate(False)

        counter_inner = ctk.CTkFrame(counter_border, width=166, height=166, corner_radius=83, fg_color=("#f2f4f7", "#1e293b"))
        counter_inner.place(relx=0.5, rely=0.5, anchor="center")
        counter_inner.pack_propagate(False)

        lbl_bakiye_title = ctk.CTkLabel(counter_inner, text="KALAN İZİN\nHAKKINIZ", font=ctk.CTkFont(size=11, weight="bold"), justify="center")
        lbl_bakiye_title.pack(pady=(35, 2))

        lbl_bakiye_count = ctk.CTkLabel(counter_inner, text=f"{kalan_izin_gun} GÜN", font=ctk.CTkFont(size=24, weight="bold"), text_color=("#1f6aa5", "#3498db"))
        lbl_bakiye_count.pack(pady=2)

    def tarih_formatla(self, entry, event):
        if event.keysym == "Backspace":
            return

        current_text = entry.get().replace("/", "")
        formatted_text = ""
        digits = "".join([c for c in current_text if c.isdigit()])[:8]

        if len(digits) > 4:
            formatted_text = f"{digits[:2]}/{digits[2:4]}/{digits[4:]}"
        elif len(digits) > 2:
            formatted_text = f"{digits[:2]}/{digits[2:]}"
        else:
            formatted_text = digits

        entry.delete(0, "end")
        entry.insert(0, formatted_text)

    def izin_turu_kontrol(self, choice):
        if choice == "Rapor":
            self.btn_submit.pack_forget() 
            self.rapor_yukle_btn.pack(pady=10, padx=25, fill="x")
            self.dosya_adi_lbl.pack(pady=5)
            self.btn_submit.pack(pady=(15, 25), padx=25, fill="x") 
        else:
            self.rapor_yukle_btn.pack_forget()
            self.dosya_adi_lbl.pack_forget()
            self.kaydedilecek_dosya_yolu = None
            self.dosya_adi_lbl.configure(text="Dosya seçilmedi", text_color="gray")

    def pdf_sec(self):
        dosya_yolu = filedialog.askopenfilename(
            title="Sağlık Raporu Seçin",
            filetypes=[("PDF Dosyaları", "*.pdf")]
        )
        if dosya_yolu:
            rapor_klasoru = os.path.join(proje_dizini, "raporlar")
            
            if not os.path.exists(rapor_klasoru):
                try:
                    os.makedirs(rapor_klasoru)
                except Exception as e:
                    messagebox.showerror("Dizin Hatası", f"Klasör oluşturulamadı: {e}")
                    return
            
            orijinal_ad = os.path.basename(dosya_yolu)
            temiz_isim = self.user_name.replace(" ", "_").lower()
            yanti_dosya_adi = f"{temiz_isim}_{orijinal_ad}"
            hedef_yol = os.path.join(rapor_klasoru, yanti_dosya_adi)
            
            try:
                shutil.copy(dosya_yolu, hedef_yol)
                self.dosya_adi_lbl.configure(text=f"✓ {yanti_dosya_adi}", text_color="#2ecc71")
                self.kaydedilecek_dosya_yolu = os.path.join("raporlar", yanti_dosya_adi)
            except Exception as e:
                self.dosya_adi_lbl.configure(text="Dosya yükleme hatası!", text_color="#e74c3c")

    # ==================== VERİTABANI İLE UYUMLU İZİN İSTEME METODU ====================
    def submit_leave_request(self):
        leave_type = self.cmb_type.get()
        start_display = self.ent_start.get().strip()
        end_display = self.ent_end.get().strip()
        desc = self.ent_desc.get().strip()

        if not start_display or not end_display:
            messagebox.showwarning("Eksik Bilgi", "Lütfen başlangıç ve bitiş tarihlerini girin.")
            return

        if leave_type == "Rapor" and not self.kaydedilecek_dosya_yolu:
            messagebox.showwarning("Eksik Belge", "Raporlu izin talepleri için sağlık raporu (PDF) yüklemek zorunludur.")
            return

        try:
            start = parse_display_date(start_display)
            end = parse_display_date(end_display)
            start_date = datetime.strptime(start, "%Y-%m-%d").date()
            end_date = datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Hatalı Tarih", "Tarihleri GG/AA/YYYY formatında girin. Örnek: 01/06/2026")
            return

        if start_date > end_date:
            messagebox.showerror("Hatalı Tarih", "Bitiş tarihi başlangıç tarihinden önce olamaz.")
            return

        if start_date < datetime.today().date():
            messagebox.showerror("Hatalı Tarih", "Geçmiş tarihli izin talebi oluşturulamaz.")
            return

        days = calculate_leave_days(start, end)
        
        if days == 0:
            messagebox.showerror("İş Günü Yok", "Seçilen tarih aralığında düşülecek iş günü bulunmuyor. Lütfen hafta içi günleri kapsayan bir aralık seçin.")
            return

        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("SELECT kalan_izin FROM users WHERE id=?", (self.user_id,))
        kalan = pointer.fetchone()[0]
        
        pointer.execute('''SELECT izin_turu, kabul_edilen_gun FROM leaves
                           WHERE user_id=? AND durum='Bekliyor' ''', (self.user_id,))
        pending_annual_days = sum(
            row[1] for row in pointer.fetchall() if is_annual_leave_type(row[0])
        )
        available_days = kalan - pending_annual_days

        if is_annual_leave_type(leave_type) and days > available_days:
            messagebox.showerror(
                "Bakiye Yetersiz",
                f"Talep ettiğiniz süre ({days} İş Günü), kullanılabilir yıllık izin hakkınızdan ({available_days} Gün) daha fazladır.\n\n"
                f"Kalan yıllık izin: {kalan} Gün\nOnay bekleyen yıllık izin: {pending_annual_days} Gün"
            )
            conn.close()
            return

        pointer.execute('''SELECT COUNT(*) FROM leaves
                           WHERE user_id=?
                             AND durum IN ('Bekliyor', 'Onaylandi')
                             AND NOT (bitis_tarihi < ? OR baslangic_tarihi > ?)''', (self.user_id, start, end))
        if pointer.fetchone()[0] > 0:
            messagebox.showerror("Çakışan Talep", "Bu tarih aralığında bekleyen veya onaylanmış başka bir izin talebiniz var.")
            conn.close()
            return

        try:
            pointer.execute('''INSERT INTO leaves (user_id, izin_turu, baslangic_tarihi, bitis_tarihi, kabul_edilen_gun, aciklama, dosya_yolu, durum)
                               VALUES (?, ?, ?, ?, ?, ?, ?, 'Bekliyor')''', 
                            (self.user_id, leave_type, start, end, days, desc, self.kaydedilecek_dosya_yolu))
            conn.commit()
            
            weekend_days = count_weekend_days(start, end)
            weekend_note = f"Aradaki {weekend_days} hafta sonu günü iş günü hesabına dahil edilmedi." if weekend_days > 0 else "Seçilen aralıkta hafta sonu olmadığı için ek düşüm uygulanmadı."
            
            messagebox.showinfo(
                "Başarılı", 
                f"İzin talebiniz başarıyla yöneticiye iletildi.\n\n"
                f"Seçilen Tarih Aralığı: {format_display_date(start)} ile {format_display_date(end)}\n"
                f"Süre: {days} İş Günü\n"
                f"{weekend_note}"
            )
        except sqlite3.Error as err:
            messagebox.showerror("Sistem Hatası", f"İzin talebi kaydedilirken SQL hatası oluştu: {err}")
        finally:
            conn.close()
            
        self.kaydedilecek_dosya_yolu = None
        self.show_dashboard()

    # --- 3. GEÇMİŞ İZİNLERİM ---
    def show_history(self):
        self.current_view = "history"
        self.clear_main_frame()
        title = ctk.CTkLabel(self.main_frame, text="İzin Geçmişim", font=ctk.CTkFont(size=28, weight="bold"))
        title.pack(anchor="w", pady=(0, 20))

        history_btn_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        history_btn_frame.pack(anchor="w", pady=(0, 10))

        btn_cancel_leave = ctk.CTkButton(
            history_btn_frame,
            text="Seçileni İptal Et / Geri Çek ✖",
            fg_color="#dc3545",
            hover_color="#c82333",
            font=ctk.CTkFont(weight="bold"),
            command=self.cancel_pending_leave
        )
        btn_cancel_leave.pack(side="left", padx=(0, 10))

        btn_delete_selected = ctk.CTkButton(
            history_btn_frame,
            text="Seçileni Sil",
            fg_color="#6c757d",
            hover_color="#5a6268",
            font=ctk.CTkFont(weight="bold"),
            command=self.delete_selected_leave
        )
        btn_delete_selected.pack(side="left", padx=(0, 10))

        btn_clear = ctk.CTkButton(
            history_btn_frame,
            text="Bekleyenler Dışındakileri Sil",
            fg_color="#dc3545",
            hover_color="#c82333",
            font=ctk.CTkFont(weight="bold"),
            command=self.clear_leave_history
        )
        btn_clear.pack(side="left")

        tree_frame = ctk.CTkFrame(self.main_frame)
        tree_frame.pack(fill="both", expand=True)
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        columns = ("id", "tur", "baslangic", "bitis", "gun", "aciklama", "red_nedeni", "durum")
        self.tree_history = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
        self.tree_history.tag_configure("approved", background="#dff5e8", foreground="#14532d")
        self.tree_history.tag_configure("pending", background="#fff4d6", foreground="#7c4a03")
        self.tree_history.tag_configure("rejected", background="#fde2e2", foreground="#7f1d1d")
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_history.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree_history.xview)
        self.tree_history.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_history.heading("id", text="ID")
        self.tree_history.heading("tur", text="Tür")
        self.tree_history.heading("baslangic", text="Başlangıç")
        self.tree_history.heading("bitis", text="Bitiş")
        self.tree_history.heading("gun", text="Net İş Günü")
        self.tree_history.heading("aciklama", text="Açıklama")
        self.tree_history.heading("red_nedeni", text="Red Nedeni")
        self.tree_history.heading("durum", text="Durum")
        
        self.tree_history.column("id", width=50, stretch=False, minwidth=50, anchor="center")
        self.tree_history.column("tur", width=120, stretch=False, minwidth=100)
        self.tree_history.column("baslangic", width=100, stretch=False, minwidth=100)
        self.tree_history.column("bitis", width=100, stretch=False, minwidth=100)
        self.tree_history.column("gun", width=100, stretch=False, minwidth=80, anchor="center")
        self.tree_history.column("aciklama", width=300, stretch=False, minwidth=150)
        self.tree_history.column("red_nedeni", width=260, stretch=False, minwidth=150)
        self.tree_history.column("durum", width=100, stretch=False, minwidth=100)
        
        self.tree_history.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        self.load_history_data()

    def load_history_data(self):
        if not hasattr(self, "tree_history") or not self.tree_history.winfo_exists():
            return

        for item in self.tree_history.get_children():
            self.tree_history.delete(item)
            
        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("SELECT id, izin_turu, baslangic_tarihi, bitis_tarihi, kabul_edilen_gun, aciklama, red_nedeni, durum FROM leaves WHERE user_id=? ORDER BY id DESC", (self.user_id,))
        for row in pointer.fetchall():
            status = row[7]
            tag = "pending"
            if status == "Onaylandi":
                tag = "approved"
            elif status == "Reddedildi":
                tag = "rejected"
            display_row = (row[0], row[1], format_display_date(row[2]), format_display_date(row[3]), row[4], row[5], row[6] or "", format_leave_status(status))
            self.tree_history.insert("", "end", values=display_row, tags=(tag,))
        conn.close()

    def cancel_pending_leave(self):
        selected = self.tree_history.focus()
        if not selected:
            messagebox.showinfo("Bilgi", "Lütfen iptal etmek istediğiniz izin talebini seçin.")
            return

        item = self.tree_history.item(selected)
        leave_id, leave_type, start_date, end_date, _, _, _, status = item["values"]

        if status != "Bekliyor":
            messagebox.showwarning("İptal Edilemez", "Sadece onay bekleyen aktif izin taleplerinizi geri çekebilirsiniz.")
            return

        if not messagebox.askyesno("Talebi Geri Çek", f"{start_date} - {end_date} tarihlerindeki {leave_type} talebinizi iptal etmek istediğinize emin misiniz?"):
            return

        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("DELETE FROM leaves WHERE id=? AND user_id=? AND durum='Bekliyor'", (leave_id, self.user_id))
        deleted_count = pointer.rowcount
        conn.commit()
        conn.close()

        if deleted_count > 0:
            messagebox.showinfo("Başarılı", "İzin talebiniz başarıyla iptal edildi.")
            self.load_history_data()
        else:
            messagebox.showwarning("Hata", "İzin talebi iptal edilemedi.")

    def delete_selected_leave(self):
        selected = self.tree_history.focus()
        if not selected:
            messagebox.showinfo("Bilgi", "Lütfen silinecek talebi seçin.")
            return

        item = self.tree_history.item(selected)
        leave_id, status = item["values"][0], item["values"][7]
        if status == "Bekliyor":
            messagebox.showwarning("Uyarı", "Bekleyen izin talepleri silinemez. İptal etmek için lütfen 'Seçileni İptal Et' butonunu kullanın.")
            return

        if not messagebox.askyesno("Talebi Sil", "Seçili izin talebi geçmişinizden silinsin mi?"):
            return

        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("DELETE FROM leaves WHERE id=? AND user_id=? AND durum != 'Bekliyor'", (leave_id, self.user_id))
        deleted_count = pointer.rowcount
        conn.commit()
        conn.close()

        self.load_history_data()
        if deleted_count:
            messagebox.showinfo("Başarılı", "İzin talebi silindi.")
        else:
            messagebox.showwarning("Uyarı", "Talep silinemedi.")

    def clear_leave_history(self):
        if not messagebox.askyesno("Bekleyenler Dışındakileri Sil", "Bekleyen talepler korunacak. Bekleyen dışındaki izin kayıtlarınız silinsin mi?"):
            return

        conn = get_connection()
        pointer = conn.cursor()
        pointer.execute("DELETE FROM leaves WHERE user_id=? AND durum != 'Bekliyor'", (self.user_id,))
        deleted_count = pointer.rowcount
        conn.commit()
        conn.close()

        self.load_history_data()
        messagebox.showinfo("Başarılı", f"{deleted_count} izin geçmişi kaydı temizlendi.")