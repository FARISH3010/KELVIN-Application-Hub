import customtkinter as ctk
import subprocess
import os
import threading
import sys
from PIL import Image

# --- 1. PATH CONFIGURATION ---
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

APP_1_PATH = os.path.join(BASE_DIR, "AI ATTENDANCE AGENT", "app.exe")
APP_2_PATH = os.path.join(BASE_DIR, "nexus-engine", "dist", "NexusEngine.exe")
APP_3_PATH = os.path.join(BASE_DIR, "project_tracker_ai_windows_desktop", "dist", "Project Tracker AI.exe")
# NEW: Path for Application 4
APP_4_PATH = os.path.join(BASE_DIR, "securerag", "app.exe")

# --- 2. IMAGE LOADER HELPER ---
def load_button_image(filename, size=(120, 120)): 
    image_path = os.path.join(BASE_DIR, filename)
    if os.path.exists(image_path):
        return ctk.CTkImage(light_image=Image.open(image_path), size=size)
    return None

# --- 3. LAUNCHER LOGIC ---
def launch_app(app_path, status_label):
    if os.path.exists(app_path):
        status_label.configure(text=f"Status: Launching...", text_color="#00FF00")
        threading.Thread(target=lambda: subprocess.run([app_path]), daemon=True).start()
    else:
        status_label.configure(text=f"Status: Error - File not found!", text_color="#FF0000")

# --- 4. UI SETUP ---
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class KelvinLauncher(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Window settings
        self.title("KELVIN Application Hub")
        
        # Perfectly maximizes the window on Windows
        self.after(0, lambda: self.state('zoomed'))
        
        # Window Icon
        icon_path = os.path.join(BASE_DIR, "logo.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)
            
        # Load Images
        self.img_app1 = load_button_image("app1_logo.png")
        self.img_app2 = load_button_image("app2_logo.png")
        self.img_app3 = load_button_image("app3_logo.png")
        self.img_app4 = load_button_image("app4_logo.png")  # <-- NEW: Load App 4 Logo
        
        # --- MAIN LAYOUT (Centered) ---
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.place(relx=0.5, rely=0.5, anchor="center")

        # Title Area
        self.title_label = ctk.CTkLabel(
            self.main_container, 
            text="SYSTEM LAUNCHER", 
            font=ctk.CTkFont(family="Consolas", size=36, weight="bold"),
            text_color="#00eeff"
        )
        self.title_label.pack(pady=(0, 10))

        self.subtitle = ctk.CTkLabel(
            self.main_container, 
            text="Select an environment to initialize", 
            font=ctk.CTkFont(family="Consolas", size=14),
            text_color="#888888"
        )
        self.subtitle.pack(pady=(0, 60))

        # --- APPS GRID ---
        self.apps_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.apps_frame.pack()

        # --- APP 1: AI ATTENDANCE ---
        self.app1_frame = ctk.CTkFrame(self.apps_frame, fg_color="transparent")
        self.app1_frame.grid(row=0, column=0, padx=30)

        self.btn_app1 = ctk.CTkButton(
            self.app1_frame, 
            text="",                   
            image=self.img_app1,       
            fg_color="transparent",    
            hover_color="#1a1a1a",     
            width=140,
            height=140,
            command=lambda: launch_app(APP_1_PATH, self.status_label)
        )
        self.btn_app1.pack()

        self.lbl_app1 = ctk.CTkLabel(
            self.app1_frame,
            text="AI ATTENDANCE\nAGENT",
            font=ctk.CTkFont(family="Consolas", size=16, weight="bold"),
            text_color="#ffffff"
        )
        self.lbl_app1.pack(pady=(15, 0))

        # --- APP 2: NEXUS ENGINE ---
        self.app2_frame = ctk.CTkFrame(self.apps_frame, fg_color="transparent")
        self.app2_frame.grid(row=0, column=1, padx=30)

        self.btn_app2 = ctk.CTkButton(
            self.app2_frame, 
            text="",                   
            image=self.img_app2,       
            fg_color="transparent",    
            hover_color="#1a1a1a",     
            width=140,
            height=140,
            command=lambda: launch_app(APP_2_PATH, self.status_label)
        )
        self.btn_app2.pack()

        self.lbl_app2 = ctk.CTkLabel(
            self.app2_frame,
            text="NEXUS\nENGINE",
            font=ctk.CTkFont(family="Consolas", size=16, weight="bold"),
            text_color="#ffffff"
        )
        self.lbl_app2.pack(pady=(15, 0))

        # --- APP 3: PROJECT TRACKER AI ---
        self.app3_frame = ctk.CTkFrame(self.apps_frame, fg_color="transparent")
        self.app3_frame.grid(row=0, column=2, padx=30)

        self.btn_app3 = ctk.CTkButton(
            self.app3_frame, 
            text="",                   
            image=self.img_app3,       
            fg_color="transparent",    
            hover_color="#1a1a1a",     
            width=140,
            height=140,
            command=lambda: launch_app(APP_3_PATH, self.status_label)
        )
        self.btn_app3.pack()

        self.lbl_app3 = ctk.CTkLabel(
            self.app3_frame,
            text="PROJECT\nTRACKER AI",
            font=ctk.CTkFont(family="Consolas", size=16, weight="bold"),
            text_color="#ffffff"
        )
        self.lbl_app3.pack(pady=(15, 0))

        # --- APP 4: SECURERAG (NEW) ---
        self.app4_frame = ctk.CTkFrame(self.apps_frame, fg_color="transparent")
        self.app4_frame.grid(row=0, column=3, padx=30)

        self.btn_app4 = ctk.CTkButton(
            self.app4_frame, 
            text="",                   
            image=self.img_app4,       
            fg_color="transparent",    
            hover_color="#1a1a1a",     
            width=140,
            height=140,
            command=lambda: launch_app(APP_4_PATH, self.status_label)
        )
        self.btn_app4.pack()

        self.lbl_app4 = ctk.CTkLabel(
            self.app4_frame,
            text="SECURE\nRAG",
            font=ctk.CTkFont(family="Consolas", size=16, weight="bold"),
            text_color="#ffffff"
        )
        self.lbl_app4.pack(pady=(15, 0))

        # --- STATUS LABEL ---
        self.status_label = ctk.CTkLabel(
            self.main_container, 
            text="Status: Idle", 
            font=ctk.CTkFont(family="Consolas", size=14),
            text_color="#555555"
        )
        self.status_label.pack(pady=(60, 0))

if __name__ == "__main__":
    app = KelvinLauncher()
    app.mainloop()