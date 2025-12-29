import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import smtplib
import os
import mimetypes
import pandas as pd
import re
from datetime import datetime
import logging
from threading import Thread
import json
import time
import uuid
import sqlite3
import requests
from html import escape
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, send_file
import io

# Setup logging
try:
    logging.basicConfig(
        filename='email_sender.log',
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
    )
    logger = logging.getLogger(__name__)

except PermissionError as e:
    print(f"Failed to configure logging: {e}")
    logging.basicConfig(level=logging.DEBUG)  # Fallback to console logging

class EmailSenderApp:
    def __init__(self, root): 

        try:
            self.root = root
            self.root.title("Advanced Email Sender with Tracking")
            self._autoslide_id = None
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            window_width = int(screen_width * 0.95)
            window_height = int(screen_height * 0.95)
            window_x = (screen_width - window_width) // 2
            window_y = (screen_height - window_height) // 2
            self.root.geometry(f"{window_width}x{window_height}+{window_x}+{window_y}")
            self.root.resizable(True, True)
            self.root.minsize(900, 700)
            self.root.configure(bg="#f0f4f8")

            # Variables
            self.choice = tk.StringVar(value='single')
            self.final_email = []
            self.recipient_names = {}
            self.attachments = []
            self.sending_in_progress = False
            self.tracking_enabled = True
            self.tracking_url = "http://127.0.0.1:5000/pixel"
            self.allowed_attachment_types = ['.pdf', '.txt', '.jpg', '.jpeg', '.png']

            # Style configuration
            self.style = ttk.Style()
            self.style.theme_use('clam')
            self.style.configure("TLabel", font=('Segoe UI', 12), background='#f0f4f8', foreground='#1e2a44')
            self.style.configure("Header.TLabel", font=('Segoe UI', 20, 'bold'), background='transparent', foreground='white')
            self.style.configure("TEntry", font=('Segoe UI', 12), padding=8)
            self.style.configure("TCheckbutton", font=('Segoe UI', 11), background='#f0f4f8')
            self.style.configure("TRadiobutton", font=('Segoe UI', 12), background='#f0f4f8')
            self.style.configure("Primary.TButton", font=('Segoe UI', 12, 'bold'), padding=12, background='#4a90e2', foreground='white', borderwidth=0)
            self.style.map("Primary.TButton", background=[('active', '#357abd')])
            self.style.configure("Sending.TButton", font=('Segoe UI', 12, 'bold'), padding=12, background='#cccccc', foreground='white', borderwidth=0)
            self.style.map("Sending.TButton", background=[('active', '#b3b3b3')])
            self.style.configure("Secondary.TButton", font=('Segoe UI', 11, 'bold'), padding=10, background='#6c757d', foreground='white', borderwidth=0)
            self.style.map("Secondary.TButton", background=[('active', '#5a6268')])
            self.style.configure("Card.TFrame", background='white', borderwidth=0)
            self.style.configure("TLabelFrame", background='white', foreground='#1e2a44', font=('Segoe UI', 10, 'bold'), padding=10)
            self.style.configure("Status.TLabel", font=('Segoe UI', 11, 'bold'), background='white')
            self.style.configure("TProgressbar", background='#4a90e2', troughcolor='#e9ecef', thickness=20)

            self.setup_gui()
            self.load_config()
            self.setup_tracking_db()
            self.start_tracking_server()
            self.check_tracking_server()
        except tk.TclError as e:
            logger.exception("Tkinter initialization error")
            messagebox.showerror("Initialization Error", f"Failed to initialize Tkinter: {str(e)}")
        except Exception as e:
            logger.exception("Initialization error")
            messagebox.showerror("Initialization Error", f"Failed to initialize app: {str(e)}")

    def setup_tracking_db(self):
        try:
            with sqlite3.connect('email_tracking.db') as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS email_tracking (
                        email_id TEXT PRIMARY KEY,
                        recipient_email TEXT,
                        subject TEXT,
                        sent_timestamp TEXT,
                        opened_timestamp TEXT
                    )
                ''')
                conn.commit()
            logger.debug("Tracking database initialized")
        except sqlite3.Error as e:
            logger.exception(f"Database setup error: {e}")
            messagebox.showerror("Database Error", f"Failed to initialize tracking database: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected database setup error")
            messagebox.showerror("Database Error", f"Unexpected error: {str(e)}")
            
    def start_tracking_server(self):
        flask_app = Flask(__name__)

        @flask_app.route('/pixel')
        def tracking_pixel():
            email_id = request.args.get('id')
            logger.info(f"Pixel hit received for email ID: {email_id}") 
            if email_id:
                self.log_email_open(email_id)
            # Transparent 1x1 GIF pixel
            gif_data = b'GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xFF\xFF\xFF!\xF9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;'
            return send_file(io.BytesIO(gif_data), mimetype='image/gif')
        
        Thread(target=lambda: flask_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False), daemon=True).start()
        #Thread(target=lambda: flask_app.run(port=5000, debug=False, use_reloader=False), daemon=True).start()
        logger.info("Tracking server started on port 5000")

    def log_email_open(self, email_id):
        try:
            with sqlite3.connect('email_tracking.db') as conn:
                cursor = conn.cursor()
                timestamp = datetime.now().isoformat()
                cursor.execute("UPDATE email_tracking SET opened_timestamp=? WHERE email_id=?", (timestamp, email_id))
                conn.commit()
                logger.info(f"Email with ID {email_id} marked as opened at {timestamp}")
        except sqlite3.Error as e:
            logger.error(f"Error logging email open: {e}")                

    def setup_gui(self):
        try:
            container = tk.Frame(self.root, bg="#f0f4f8")
            container.pack(fill="both", expand=True)

            self.canvas = tk.Canvas(container, bg="#f0f4f8", highlightthickness=0)
            scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
            self.scrollable_frame = tk.Frame(self.canvas, bg="#f0f4f8")

            def update_scroll_region(event):
                self.canvas.configure(scrollregion=(0, 0, event.width, event.height))
            self.scrollable_frame.bind("<Configure>", update_scroll_region)

            self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")

            def update_canvas_width(event):
                canvas_width = event.width - 20
                self.canvas.itemconfig(self.canvas_window, width=canvas_width)
                self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.bind("<Configure>", update_canvas_width)
            self.canvas.configure(yscrollcommand=scrollbar.set)

            def on_mouse_wheel(event):
                self.canvas.yview_scroll(-1 * (event.delta // 120), "units")
                self.schedule_autoslide()
            # self.canvas.bind_all("<MouseWheel>", on_mouse_wheel)

            self.canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10)
            scrollbar.pack(side="right", fill="y")

            screen_width = self.root.winfo_screenwidth()
            window_width = int(screen_width * 0.95)
            header_canvas = tk.Canvas(self.scrollable_frame, height=80, bg="#f0f4f8", highlightthickness=0)
            header_canvas.pack(fill="x", pady=0)
            header_canvas.create_rectangle(0, 0, window_width, 80, fill="", outline="")
            for i in range(80):
                color = f"#{(255-int(i*2)):02x}{(105-int(i*0.5)):02x}{(229+int(i*0.2)):02x}"
                header_canvas.create_line(0, i, window_width, i, fill=color)
            header_label = ttk.Label(header_canvas, text="Advanced Email Sender", style="Header.TLabel")
            header_canvas.create_window(window_width//2, 40, window=header_label)

            shadow_frame = tk.Frame(self.scrollable_frame, bg="#d8dee9", height=4)
            shadow_frame.pack(fill="x")

            main_frame = ttk.Frame(self.scrollable_frame, style="Card.TFrame", padding=20)
            main_frame.pack(fill="x", padx=10, pady=15)
            main_frame.configure(relief="flat")
            shadow_canvas = tk.Canvas(main_frame, height=4, bg="#d8dee9", highlightthickness=0)
            shadow_canvas.place(x=0, y=-4, relwidth=1)
            shadow_canvas.create_rectangle(0, 0, window_width, 4, fill="#d8dee9", outline="")

            choice_frame = tk.Frame(main_frame, bg="white")
            choice_frame.pack(fill="x", pady=8)
            ttk.Radiobutton(choice_frame, text='Single Email', variable=self.choice, value='single',
                            command=self.toggle_mode).pack(side="left", padx=20)
            ttk.Radiobutton(choice_frame, text='Multiple Emails', variable=self.choice, value='multiple',
                            command=self.toggle_mode).pack(side="left", padx=20)

            sender_frame = ttk.LabelFrame(main_frame, text="Sender Email")
            sender_frame.pack(fill="x", pady=8)
            self.sender_label = ttk.Label(sender_frame, text="siddhnath8090@gmail.com", font=('Segoe UI', 12))
            self.sender_label.pack(side="left", padx=10, pady=8)

            to_frame = ttk.LabelFrame(main_frame, text="To (Email Address)")
            to_frame.pack(fill="x", pady=8)
            self.to_entry = ttk.Entry(to_frame, width=40)
            self.to_entry.pack(side="left", padx=10, pady=8)
            self.search_btn = ttk.Button(to_frame, text="Browse CSV 📑", command=self.search_csv, state="disabled", style="Secondary.TButton")
            self.search_btn.pack(side="left", padx=10)

            subject_frame = ttk.LabelFrame(main_frame, text="Subject")
            subject_frame.pack(fill="x", pady=8)
            self.subject_entry = ttk.Entry(subject_frame, width=50)
            self.subject_entry.pack(fill="x", padx=10, pady=8)

            body_frame = ttk.LabelFrame(main_frame, text="Message")
            body_frame.pack(fill="x", pady=8)
            self.text_area = tk.Text(body_frame, height=8, font=('Segoe UI', 12), relief="flat", borderwidth=1, bg="#f8f9fa")
            self.text_area.pack(fill="x", padx=10, pady=8)

            attach_frame = tk.Frame(main_frame, bg="white")
            attach_frame.pack(fill="x", pady=8)
            ttk.Button(attach_frame, text="Add Attachment 📎", command=self.add_attachment, style="Secondary.TButton").pack(side="left", padx=10)
            self.attach_label = ttk.Label(attach_frame, text="No attachments", wraplength=300)
            self.attach_label.pack(side="left", padx=15)

            self.status_frame = ttk.LabelFrame(main_frame, text="Status", padding=10)
            self.status_frame.pack(fill="x", pady=8)

            status_grid = tk.Frame(self.status_frame, bg="white")
            status_grid.pack(fill="x", pady=8)

            ttk.Label(status_grid, text="Total:", style="Status.TLabel").grid(row=0, column=0, padx=10, pady=5, sticky="w")
            self.total_label = ttk.Label(status_grid, text="0", style="Status.TLabel", foreground='#1e2a44')
            self.total_label.grid(row=0, column=1, padx=10, pady=5, sticky="w")
            ttk.Label(status_grid, text="Sent:", style="Status.TLabel").grid(row=0, column=2, padx=10, pady=5, sticky="w")
            self.sent_label = ttk.Label(status_grid, text="0", style="Status.TLabel", foreground='#28a745')
            self.sent_label.grid(row=0, column=3, padx=10, pady=5, sticky="w")
            ttk.Label(status_grid, text="Failed:", style="Status.TLabel").grid(row=1, column=0, padx=10, pady=5, sticky="w")
            self.failed_label = ttk.Label(status_grid, text="0", style="Status.TLabel", foreground='#dc3545')
            self.failed_label.grid(row=1, column=1, padx=10, pady=5, sticky="w")
            ttk.Label(status_grid, text="Left:", style="Status.TLabel").grid(row=1, column=2, padx=10, pady=5, sticky="w")
            self.left_label = ttk.Label(status_grid, text="0", style="Status.TLabel", foreground='#1e2a44')
            self.left_label.grid(row=1, column=3, padx=10, pady=5, sticky="w")
            ttk.Label(status_grid, text="Tracking:", style="Status.TLabel").grid(row=2, column=0, padx=10, pady=5, sticky="w")
            self.tracking_label = ttk.Label(status_grid, text="Enabled" if self.tracking_enabled else "Disabled", style="Status.TLabel", foreground='#28a745' if self.tracking_enabled else '#dc3545')
            self.tracking_label.grid(row=2, column=1, padx=10, pady=5, sticky="w")
            ttk.Label(status_grid, text="Current Time:", style="Status.TLabel").grid(row=2, column=2, padx=10, pady=5, sticky="w")
            self.time_label = ttk.Label(status_grid, text=datetime.now().strftime('%I:%M %p %Z on %A, %B %d, %Y'), style="Status.TLabel", foreground='#1e2a44')
            self.time_label.grid(row=2, column=3, columnspan=3, padx=10, pady=5, sticky="w")
            self.update_time_label()

            self.progress = ttk.Progressbar(main_frame, length=400, mode='determinate')
            self.progress.pack(pady=12)

            self.btn_frame = tk.Frame(main_frame, bg="white")
            self.btn_frame.pack(fill="x", pady=12)
            self.send_btn = ttk.Button(self.btn_frame, text="Send Emails 🚀", command=self.start_sending, style="Primary.TButton", width=20)
            self.send_btn.pack(side="left", padx=10)
            ttk.Button(self.btn_frame, text="Clear 🧹", command=self.clear_fields, style="Secondary.TButton").pack(side="left", padx=10)
            ttk.Button(self.btn_frame, text="Settings ⚙", command=self.open_settings, style="Secondary.TButton").pack(side="left", padx=10)
            ttk.Button(self.btn_frame, text="View Tracking 📊", command=self.view_tracking, style="Secondary.TButton").pack(side="left", padx=10)
            ttk.Button(self.btn_frame, text="Export Tracking 📋", command=self.export_tracking, style="Secondary.TButton").pack(side="left", padx=10)
            ttk.Button(self.btn_frame, text="Exit ❌", command=self.exit_app, style="Secondary.TButton").pack(side="right", padx=10)

            self.root.after(100, self.scroll_to_bottom)
        except tk.TclError as e:
            logger.exception("GUI setup TclError")
            messagebox.showerror("GUI Error", f"Failed to setup GUI: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected GUI setup error")
            messagebox.showerror("GUI Error", f"Unexpected error in GUI setup: {str(e)}")

    def check_tracking_server(self):
        try:
            response = requests.get(self.tracking_url, timeout=2)
            if response.status_code != 200:
                raise ConnectionError
            self.tracking_label.config(text="Enabled", foreground='#28a745')
        except (requests.ConnectionError, requests.Timeout):
            logger.warning("Tracking server not reachable, disabling tracking")
            self.tracking_enabled = False
            self.tracking_label.config(text="Disabled", foreground='#dc3545')
            messagebox.showwarning("Tracking Warning", "Tracking server not running at http://localhost:5000/pixel. Tracking disabled.")

    def schedule_autoslide(self):
        try:
            if self._autoslide_id is not None:
                try:
                    self.root.after_cancel(self._autoslide_id)
                except tk.TclError as e:
                    logger.warning(f"Failed to cancel autoslide: {e}")
            self._autoslide_id = self.root.after(300, self.autoslide)
        except tk.TclError as e:
            logger.error(f"Autoslide schedule TclError: {e}")
        except Exception as e:
            logger.exception("Unexpected autoslide schedule error")
            messagebox.showerror("Autoslide Error", f"Failed to schedule autoslide: {str(e)}")

    def autoslide(self):
        try:
            current_pos = self.canvas.yview()[1]
            if current_pos < 1.0:
                self.canvas.yview_scroll(1, "units")
                self._autoslide_id = self.root.after(50, self.autoslide)
            else:
                self.scroll_to_bottom()
        except tk.TclError as e:
            logger.error(f"Autoslide TclError: {e}")
        except Exception as e:
            logger.exception("Unexpected autoslide error")
            messagebox.showerror("Autoslide Error", f"Failed to perform autoslide: {str(e)}")

    def update_time_label(self):
        try:
            self.time_label.config(text=datetime.now().strftime('%I:%M %p %Z on %A, %B %d, %Y'))
            self.root.after(1000, self.update_time_label)
        except tk.TclError as e:
            logger.error(f"Time label update TclError: {e}")
        except Exception as e:
            logger.exception("Unexpected time label update error")
            messagebox.showerror("Time Update Error", f"Failed to update time label: {str(e)}")

    def scroll_to_bottom(self):
        try:
            self.canvas.yview_moveto(1.0)
        except tk.TclError as e:
            logger.error(f"Scroll to bottom TclError: {e}")
        except Exception as e:
            logger.exception("Unexpected scroll to bottom error")
            messagebox.showerror("Scroll Error", f"Failed to scroll to bottom: {str(e)}")

    def load_config(self):
        try:
            if os.path.exists('config.json'):
                with open('config.json', 'r') as f:
                    config = json.load(f)
                    self.credentials = {
                        'email': config.get('email', ''),
                        'password': config.get('password', ''),
                        'delay': config.get('delay', '30')
                    }
                    self.sender_label.config(text=self.credentials['email'] if self.credentials['email'] else "Not configured")
            else:
                self.credentials = {'email': 'siddhnath809@gmail.com', 'password': 'mkkf gjfn ralk wnjp', 'delay': '30'}
                self.sender_label.config(text="siddhnath809@gmail.com")
            logger.debug("Configuration loaded successfully")
        except json.JSONDecodeError as e:
            logger.error(f"Config JSON decode error: {e}")
            messagebox.showerror("Config Error", f"Invalid config.json format: {str(e)}")
        except PermissionError as e:
            logger.error(f"Config permission error: {e}")
            messagebox.showerror("Config Error", f"Permission denied for config.json: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected config load error")
            messagebox.showerror("Config Error", f"Unexpected error loading config: {str(e)}")

    def save_config(self, email, password, delay):
        try:
            if not self.validate_email(email):
                raise ValueError("Invalid email address")
            if not delay.isdigit() or int(delay) < 0:
                raise ValueError("Delay must be a non-negative number")
            config = {'email': email, 'password': password, 'delay': delay}
            with open('config.json', 'w') as f:
                json.dump(config, f)
            self.credentials = config
            self.sender_label.config(text=self.credentials['email'] if self.credentials['email'] else "Not configured")
            logger.debug("Configuration saved successfully")
        except PermissionError as e:
            logger.error(f"Config save permission error: {e}")
            messagebox.showerror("Config Error", f"Permission denied for config.json: {str(e)}")
        except ValueError as e:
            logger.error(f"Config save validation error: {e}")
            messagebox.showerror("Config Error", str(e))
        except Exception as e:
            logger.exception("Unexpected config save error")
            messagebox.showerror("Config Error", f"Unexpected error saving config: {str(e)}")

    def validate_email(self, email):
        try:
            if not isinstance(email, str):
                return False
            pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
            return re.match(pattern, email) is not None
        except TypeError as e:
            logger.error(f"Email validation TypeError: {e}")
            return False
        except Exception as e:
            logger.exception("Unexpected email validation error")
            return False

    def toggle_mode(self):
        try:
            if self.choice.get() == 'multiple':
                self.search_btn.config(state="normal")
                self.to_entry.config(state='readonly')
            else:
                self.search_btn.config(state="disabled")
                self.to_entry.config(state='normal')
                self.to_entry.delete(0, tk.END)
                self.final_email = []
                self.recipient_names = {}
                self.update_status_labels()
            self.scroll_to_bottom()
            logger.debug(f"Mode toggled to {self.choice.get()}")
        except tk.TclError as e:
            logger.error(f"Toggle mode TclError: {e}")
            messagebox.showerror("GUI Error", f"Error toggling mode: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected toggle mode error")
            messagebox.showerror("GUI Error", f"Unexpected error toggling mode: {str(e)}")

    def search_csv(self):
        try:
            path = filedialog.askopenfilename(
                initialdir='c:/',
                title='Select CSV File',
                filetypes=[("CSV files", ".csv"), ("Excel files", ".xlsx")]
            )
            if not path:
                logger.debug("No file selected in search_csv")
                return

            if path.endswith('.csv'):
                data = pd.read_csv(path)
            else:
                data = pd.read_excel(path)

            if "ID" not in data.columns:
                raise KeyError("File must contain an 'ID' column with email addresses")

            emails = list(data["ID"])
            self.final_email = [email for email in emails if pd.notnull(email) and self.validate_email(str(email))]
            self.recipient_names = {}
            if "Name" in data.columns:
                for index, row in data.iterrows():
                    if pd.notnull(row["ID"]) and self.validate_email(str(row["ID"])):
                        self.recipient_names[str(row["ID"])] = str(row["Name"]) if pd.notnull(row["Name"]) else ""

            if not self.final_email:
                raise ValueError("File does not contain any valid email addresses")

            self.to_entry.config(state='normal')
            self.to_entry.delete(0, tk.END)
            self.to_entry.insert(0, os.path.basename(path))
            self.to_entry.config(state='readonly')
            self.update_status_labels()
            self.scroll_to_bottom()
            logger.debug(f"Loaded {len(self.final_email)} valid emails from {path}")
        except FileNotFoundError as e:
            logger.error(f"CSV file not found: {e}")
            messagebox.showerror("File Error", f"File not found: {str(e)}")
        except pd.errors.ParserError as e:
            logger.error(f"CSV parse error: {e}")
            messagebox.showerror("File Error", f"Invalid CSV format: {str(e)}")
        except KeyError as e:
            logger.error(f"CSV key error: {e}")
            messagebox.showerror("File Error", str(e))
        except ValueError as e:
            logger.error(f"CSV value error: {e}")
            messagebox.showerror("File Error", str(e))
        except Exception as e:
            logger.exception("Unexpected CSV load error")
            messagebox.showerror("File Error", f"Unexpected error loading CSV: {str(e)}")

    def add_attachment(self):
        try:
            file = filedialog.askopenfile(initialdir='c:/', title='Select File')
            if not file:
                logger.debug("No file selected in add_attachment")
                return
            filepath = file.name
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"File not found: {filepath}")

            file_ext = os.path.splitext(filepath)[1].lower()
            if file_ext not in self.allowed_attachment_types:
                raise ValueError(f"File type {file_ext} not allowed. Allowed: {', '.join(self.allowed_attachment_types)}")

            file_size = os.path.getsize(filepath) / (1024 * 1024)  # MB
            if file_size > 5:
                raise ValueError("File size exceeds 5MB")

            total_size = sum(os.path.getsize(f) for f in self.attachments) + os.path.getsize(filepath)
            encoded_size = total_size * 1.33 / (1024 * 1024)
            if encoded_size > 20:
                raise ValueError("Total message size exceeds 20MB limit")

            self.attachments.append(filepath)
            self.attach_label.config(text=f"Attachments: {len(self.attachments)} file(s)")
            file.close()
            self.scroll_to_bottom()
            logger.debug(f"Added attachment: {filepath}")
        except FileNotFoundError as e:
            logger.error(f"Attachment file not found: {e}")
            messagebox.showerror("File Error", str(e))
        except ValueError as e:
            logger.error(f"Attachment value error: {e}")
            messagebox.showwarning("Warning", str(e))
        except PermissionError as e:
            logger.error(f"Attachment permission error: {e}")
            messagebox.showerror("File Error", f"Permission denied for {filepath}: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected attachment error")
            messagebox.showerror("File Error", f"Unexpected error adding attachment: {str(e)}")

    def generate_tracking_pixel(self, email_id):
        if not self.tracking_enabled:
            logger.debug("Tracking disabled, no pixel generated")
            return ""
        try:
            response = requests.get(self.tracking_url, timeout=2)
            if response.status_code != 200:
                raise ConnectionError("Tracking server not available")
        except (requests.ConnectionError, requests.Timeout):
            logger.warning("Tracking server not reachable, disabling tracking")
            self.tracking_enabled = False
            self.tracking_label.config(text="Disabled", foreground='#dc3545')
            return ""
        pixel = f'<img src="{self.tracking_url}?id={email_id}" alt="" width="1" height="1" style="display:none" />'
        logger.debug(f"Generated tracking pixel for email_id: {email_id}")
        return pixel

    def send_single_email(self, to_address, subject, body):
        try:
            email_id = str(uuid.uuid4())
            recipient_name = self.recipient_names.get(to_address, "")
            personalized_subject = subject.replace("{name}", recipient_name) if "{name}" in subject else subject
            personalized_body = escape(body.replace("{name}", recipient_name)) if "{name}" in body else escape(body)

            message = MIMEMultipart('alternative')
            message['Subject'] = personalized_subject
            message['From'] = f"{self.credentials['email'].split('@')[0]} <{self.credentials['email']}>"
            message['To'] = to_address
            message['Reply-To'] = self.credentials['email']
            message['Date'] = datetime.now().strftime('%a, %d %b %Y %H:%M:%S %z')
            message['Message-ID'] = f"<{datetime.now().timestamp()}@{self.credentials['email'].split('@')[1]}>"

            plain_body = f"{personalized_body}\n\nThis email was sent by Advanced Email Sender."
            part1 = MIMEText(plain_body, 'plain')
            message.attach(part1)
            
            formatted_body = personalized_body.replace('\n', '<br>')
            html_body = f"""
            <html>
                <body>
                    <p>{formatted_body}</p>
                    <br>
                    {self.generate_tracking_pixel(email_id)}
                    <p><small>This email was sent by Advanced Email Sender.</small></p>
                </body>
            </html>
            """
            
            part2 = MIMEText(html_body, 'html')
            message.attach(part2)

            for filepath in self.attachments:
                ctype, encoding = mimetypes.guess_type(filepath)
                if ctype is None or encoding is not None:
                    ctype = 'application/octet-stream'
                maintype, subtype = ctype.split('/', 1)

                with open(filepath, 'rb') as f:
                    file_data = f.read()

                attachment = MIMEBase(maintype, subtype)
                attachment.set_payload(file_data)
                encoders.encode_base64(attachment)
                attachment.add_header('Content-Disposition', 'attachment', filename=os.path.basename(filepath))
                attachment.add_header('Content-Transfer-Encoding', 'base64')
                message.attach(attachment)

            logger.info(f"Sending email to {to_address} with tracking ID {email_id}, subject: {personalized_subject}")

            with sqlite3.connect('email_tracking.db') as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO email_tracking (email_id, recipient_email, subject, sent_timestamp) VALUES (?, ?, ?, ?)",
                    (email_id, to_address, personalized_subject, datetime.now().isoformat())
                )
                conn.commit()
                logger.debug(f"Inserted tracking record for email_id: {email_id}")

            with smtplib.SMTP('smtp.gmail.com', 587, timeout=30) as s:
                s.starttls()
                s.login('siddhnath8090@gmail.com', 'mkkf gjfn ralk wnjp')
                s.send_message(message)

            logger.info(f"Successfully sent email to {to_address}")
            return "sent"
       

        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP auth error for {to_address}: {e}")
            messagebox.showerror("SMTP Error", "Authentication failed. Check email/password in Settings. Use an App Password for Gmail (generate at myaccount.google.com/security).")
            return "fail"
        except smtplib.SMTPConnectError as e:
            logger.error(f"SMTP connect error for {to_address}: {e}")
            messagebox.showerror("SMTP Error", f"Failed to connect to SMTP server: {str(e)}")
            return "fail"
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error for {to_address}: {e}")
            messagebox.showerror("SMTP Error", f"Failed to send email: {str(e)}")
            return "fail"
        except OSError as e:
            logger.error(f"Network error for {to_address}: {e}")
            messagebox.showerror("Network Error", f"Network issue: {str(e)}")
            return "fail"
        except Exception as e:
            logger.exception(f"Send email error for {to_address}")
            messagebox.showerror("Send Error", f"Unexpected error sending email: {str(e)}")
            return "fail"

    def send_emails_thread(self):
        try:
            if not self.credentials.get('email') or not self.credentials.get('password'):
                raise ValueError("Email credentials not configured")

            subject = self.subject_entry.get().strip()
            body = self.text_area.get(1.0, tk.END).strip()

            if not subject or not body:
                raise ValueError("Subject and message body are required")
            if len(subject) > 998:
                raise ValueError("Subject line too long (max 998 characters)")

            if self.choice.get() == 'single':
                to_address = self.to_entry.get().strip()
                if not to_address:
                    raise ValueError("Recipient email address is required")
                if not self.validate_email(to_address):
                    raise ValueError("Invalid email address")

                result = self.send_single_email(to_address, subject, body)
                if result == "sent":
                    self.root.after(0, lambda: messagebox.showinfo("Success", f"Email sent to {to_address} from {self.credentials['email']}"))
                else:
                    self.root.after(0, lambda: messagebox.showerror("Error", f"Failed to send email from {self.credentials['email']}"))
                self.sending_in_progress = False
                self.root.after(0, lambda: self.send_btn.configure(text="Send Emails 🚀", style="Primary.TButton", state="normal"))
                self.root.after(0, self.scroll_to_bottom)

            else:
                if not self.final_email:
                    raise ValueError("No email addresses loaded from CSV")

                sent = 0
                failed = 0
                total = len(self.final_email)
                self.root.after(0, lambda: self.progress.configure(maximum=total))

                with ThreadPoolExecutor(max_workers=5) as executor:
                    futures = [executor.submit(self.send_single_email, email, subject, body) for email in self.final_email]
                    for i, future in enumerate(futures):
                        if not self.sending_in_progress:
                            break
                        start_time = time.time()
                        result = future.result()
                        if result == "sent":
                            sent += 1
                        else:
                            failed += 1
                        self.root.after(0, lambda v=i+1: self.progress.configure(value=v))
                        self.root.after(0, lambda s=sent, f=failed, t=total: self.update_status_labels(s, f, t))
                        self.root.update()
                        elapsed_time = time.time() - start_time
                        delay = float(self.credentials.get('delay', '30'))
                        remaining_delay = max(0, delay - elapsed_time)
                        if i < len(self.final_email) - 1:
                            time.sleep(remaining_delay)
                            logger.info(f"Waited {remaining_delay:.2f} seconds before next email")

                self.root.after(0, lambda: messagebox.showinfo("Completed", f"Emails sent from {self.credentials['email']}:\nSent: {sent}\nFailed: {failed}"))
                self.sending_in_progress = False
                self.root.after(0, lambda: self.send_btn.configure(text="Send Emails 🚀", style="Primary.TButton", state="normal"))
                self.root.after(0, lambda: self.progress.configure(value=0))
                self.root.after(0, self.scroll_to_bottom)

        except ValueError as e:
            logger.error(f"Input validation error: {e}")
            self.root.after(0, lambda: messagebox.showerror("Input Error", str(e)))
            self.sending_in_progress = False
            self.root.after(0, lambda: self.send_btn.configure(text="Send Emails 🚀", style="Primary.TButton", state="normal"))
            self.root.after(0, lambda: self.progress.configure(value=0))
            self.root.after(0, self.scroll_to_bottom)
        except Exception as e:
            logger.exception("Send emails thread error")
            self.root.after(0, lambda: messagebox.showerror("Send Error", f"Unexpected error sending emails: {str(e)}"))
            self.sending_in_progress = False
            self.root.after(0, lambda: self.send_btn.configure(text="Send Emails 🚀", style="Primary.TButton", state="normal"))
            self.root.after(0, lambda: self.progress.configure(value=0))
            self.root.after(0, self.scroll_to_bottom)

    def start_sending(self):
        try:
            if self.sending_in_progress:
                if messagebox.askyesno("Confirm Stop", "Stop sending emails?"):
                    self.sending_in_progress = False
                    self.progress['value'] = 0
                    self.send_btn.configure(text="Send Emails 🚀", style="Primary.TButton", state="normal")
                    self.scroll_to_bottom()
                return

            self.sending_in_progress = True
            self.send_btn.configure(text="Sending... (Stop) ⏹", style="Sending.TButton", state="normal")
            self.progress['value'] = 0
            Thread(target=self.send_emails_thread, daemon=True).start()
            self.scroll_to_bottom()
        except tk.TclError as e:
            logger.error(f"Start sending TclError: {e}")
            messagebox.showerror("GUI Error", f"Error starting send: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected start sending error")
            messagebox.showerror("Send Error", f"Unexpected error starting send: {str(e)}")

    def update_status_labels(self, sent=0, failed=0, total=None):
        try:
            total = total if total is not None else len(self.final_email)
            self.total_label.config(text=f"{total}")
            self.sent_label.config(text=f"{sent}")
            self.failed_label.config(text=f"{failed}")
            self.left_label.config(text=f"{total - (sent + failed)}")
            self.scroll_to_bottom()
            logger.debug(f"Status updated: Total={total}, Sent={sent}, Failed={failed}, Left={total - (sent + failed)}")
        except tk.TclError as e:
            logger.error(f"Status labels update TclError: {e}")
            messagebox.showerror("GUI Error", f"Error updating status: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected status labels update error")
            messagebox.showerror("GUI Error", f"Unexpected error updating status: {str(e)}")

    def clear_fields(self):
        try:
            self.to_entry.config(state='normal')
            self.to_entry.delete(0, tk.END)
            self.subject_entry.delete(0, tk.END)
            self.text_area.delete(1.0, tk.END)
            self.attachments = []
            self.attach_label.config(text="No attachments")
            self.final_email = []
            self.recipient_names = {}
            self.update_status_labels()
            self.progress['value'] = 0
            self.scroll_to_bottom()
            logger.debug("Fields cleared")
        except tk.TclError as e:
            logger.error(f"Clear fields TclError: {e}")
            messagebox.showerror("GUI Error", f"Error clearing fields: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected clear fields error")
            messagebox.showerror("GUI Error", f"Unexpected error clearing fields: {str(e)}")

    def open_settings(self):
        try:
            settings_window = tk.Toplevel(self.root)
            settings_window.title("Settings")
            settings_window.geometry("450x450+300+200")
            settings_window.configure(bg="#f0f4f8")

            ttk.Label(settings_window, text="Email Credentials", font=('Segoe UI', 16, 'bold'), background='#f0f4f8').pack(pady=12)
            frame = ttk.Frame(settings_window, style="Card.TFrame", padding=20)
            frame.pack(fill="both", expand=True, padx=20, pady=12)

            ttk.Label(frame, text="Email Address:").pack(anchor="w")
            email_entry = ttk.Entry(frame, width=30)
            email_entry.pack(fill="x", pady=8)
            email_entry.insert(0, self.credentials.get('email', ''))

            ttk.Label(frame, text="Password:").pack(anchor="w")
            password_entry = ttk.Entry(frame, width=30, show="*")
            password_entry.pack(fill="x", pady=8)
            password_entry.insert(0, self.credentials.get('password', ''))

            ttk.Label(frame, text="Note: For Gmail, use an App Password (generate at myaccount.google.com/security)", font=('Segoe UI', 10, 'italic')).pack(anchor="w", pady=5)

            ttk.Label(frame, text="Delay between emails (seconds):").pack(anchor="w")
            delay_entry = ttk.Entry(frame, width=30)
            delay_entry.pack(fill="x", pady=8)
            delay_entry.insert(0, self.credentials.get('delay', '30'))

            btn_frame = tk.Frame(frame, bg="white")
            btn_frame.pack(fill="x", pady=20)
            ttk.Button(btn_frame, text="Save 💾", command=lambda: self.save_config(email_entry.get(), password_entry.get(), delay_entry.get()), style="Primary.TButton").pack(side="left", padx=10)
            ttk.Button(btn_frame, text="Cancel 🚫", command=settings_window.destroy, style="Secondary.TButton").pack(side="left", padx=10)

            self.scroll_to_bottom()
            logger.debug("Settings window opened")
        except tk.TclError as e:
            logger.error(f"Open settings TclError: {e}")
            messagebox.showerror("GUI Error", f"Error opening settings: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected open settings error")
            messagebox.showerror("GUI Error", f"Unexpected error opening settings: {str(e)}")

    def view_tracking(self):
        try:
            tracking_window = tk.Toplevel(self.root)
            tracking_window.title("Email Tracking Status")
            tracking_window.geometry("800x500+200+150")
            tracking_window.configure(bg="#f0f4f8")

            ttk.Label(tracking_window, text="Email Tracking Status", font=('Segoe UI', 16, 'bold'), background='#f0f4f8').pack(pady=12)
            frame = ttk.Frame(tracking_window, style="Card.TFrame", padding=20)
            frame.pack(fill="both", expand=True, padx=20, pady=12)

            tree = ttk.Treeview(frame, columns=("Recipient", "Subject", "Sent Time", "Opened Time"), show="headings")
            tree.heading("Recipient", text="Recipient Email")
            tree.heading("Subject", text="Subject")
            tree.heading("Sent Time", text="Sent Time")
            tree.heading("Opened Time", text="Opened Time")
            tree.column("Recipient", width=200)
            tree.column("Subject", width=250)
            tree.column("Sent Time", width=150)
            tree.column("Opened Time", width=150)
            tree.pack(fill="both", expand=True)

            scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            scrollbar.pack(side="right", fill="y")
            tree.configure(yscrollcommand=scrollbar.set)

            with sqlite3.connect('email_tracking.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT recipient_email, subject, sent_timestamp, opened_timestamp FROM email_tracking ORDER BY sent_timestamp DESC")
                for row in cursor.fetchall():
                    opened_time = row[3] if row[3] else "Not Opened"
                    tree.insert("", tk.END, values=(row[0], row[1], row[2], opened_time))
                logger.debug("Tracking data loaded")

            ttk.Button(frame, text="Refresh 🔄", command=lambda: self.refresh_tracking(tree), style="Secondary.TButton").pack(pady=10)
            ttk.Button(frame, text="Close 🚫", command=tracking_window.destroy, style="Secondary.TButton").pack(pady=5)
        except sqlite3.Error as e:
            logger.exception(f"Tracking view database error: {e}")
            messagebox.showerror("Database Error", f"Failed to load tracking data: {str(e)}")
        except tk.TclError as e:
            logger.error(f"Tracking view TclError: {e}")
            messagebox.showerror("GUI Error", f"Error displaying tracking status: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected tracking view error")
            messagebox.showerror("GUI Error", f"Unexpected error displaying tracking: {str(e)}")

    def refresh_tracking(self, tree):
        try:
            for item in tree.get_children():
                tree.delete(item)
            with sqlite3.connect('email_tracking.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT recipient_email, subject, sent_timestamp, opened_timestamp FROM email_tracking ORDER BY sent_timestamp DESC")
                for row in cursor.fetchall():
                    opened_time = row[3] if row[3] else "Not Opened"
                    tree.insert("", tk.END, values=(row[0], row[1], row[2], opened_time))
                logger.debug("Tracking data refreshed")
        except sqlite3.Error as e:
            logger.exception(f"Refresh tracking database error: {e}")
            messagebox.showerror("Database Error", f"Failed to refresh tracking data: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected refresh tracking error")
            messagebox.showerror("Database Error", f"Unexpected error refreshing tracking data: {str(e)}")

    def export_tracking(self):
        try:
            with sqlite3.connect('email_tracking.db') as conn:
                df = pd.read_sql_query("SELECT * FROM email_tracking", conn)
                path = filedialog.asksaveasfilename(
                    initialdir='c:/',
                    title='Save Tracking Data',
                    filetypes=[("CSV files", "*.csv")],
                    defaultextension=".csv"
                )
                if path:
                    df.to_csv(path, index=False)
                    messagebox.showinfo("Export", f"Tracking data exported to {path}")
                    logger.debug(f"Tracking data exported to {path}")
        except sqlite3.Error as e:
            logger.exception(f"Export tracking database error: {e}")
            messagebox.showerror("Database Error", f"Failed to export tracking data: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected export tracking error")
            messagebox.showerror("Export Error", f"Unexpected error exporting tracking data: {str(e)}")

    def exit_app(self):
        try:
            if messagebox.askyesno("Confirm Exit", "Do you want to exit?"):
                self.sending_in_progress = False
                self.root.destroy()
                logger.debug("Application exited")
        except tk.TclError as e:
            logger.error(f"Exit app TclError: {e}")
            messagebox.showerror("GUI Error", f"Error exiting app: {str(e)}")
        except Exception as e:
            logger.exception("Unexpected exit app error")
            messagebox.showerror("GUI Error", f"Unexpected error exiting app: {str(e)}")

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = EmailSenderApp(root)
        root.mainloop()
    except Exception as e:
        logger.exception("Main execution error")
        messagebox.showerror("Main Error", f"Unexpected error: {str(e)}")
        
