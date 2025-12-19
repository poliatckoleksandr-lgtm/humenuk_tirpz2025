import tkinter as tk
from tkinter import ttk, messagebox
import json
import datetime
import threading
import time
import os

DB_FILE = "notes_db.json"

COLOR_BG = "#2b2b2b"
COLOR_FG = "#ffffff"
COLOR_ACCENT = "#4a90e2" 
COLOR_ACCENT_HOVER = "#357abd"
COLOR_FIELD_BG = "#3c3f41"
FONT_MAIN = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_HEADER = ("Segoe UI", 12, "bold")

class Note:
    """Структура нотатки без змін"""
    def __init__(self, title, content, is_done=False, reminder_time=None):
        self.title = title
        self.content = content
        self.is_done = is_done
        self.reminder_time = reminder_time

    def to_dict(self):
        return {
            "title": self.title,
            "content": self.content,
            "is_done": self.is_done,
            "reminder_time": self.reminder_time
        }

    @staticmethod
    def from_dict(data):
        return Note(data["title"], data["content"], data["is_done"], data.get("reminder_time"))

class ModernNotesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("TaskMaster Pro") # Змінено назву вікна
        self.root.geometry("500x700") # Змінено пропорції (вертикальні)
        self.root.configure(bg=COLOR_BG)

        self.notes = []
        self.load_notes()

        # Налаштування стилів (Dark Theme)
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        self.style.configure("TFrame", background=COLOR_BG)
        self.style.configure("TLabel", background=COLOR_BG, foreground=COLOR_FG, font=FONT_MAIN)
        self.style.configure("TButton", background=COLOR_FIELD_BG, foreground=COLOR_FG, borderwidth=1, font=FONT_MAIN)
        self.style.map("TButton", background=[("active", COLOR_ACCENT)])
        
        # Стиль для таблиці
        self.style.configure("Treeview", 
                             background=COLOR_FIELD_BG, 
                             foreground=COLOR_FG, 
                             fieldbackground=COLOR_FIELD_BG,
                             font=FONT_MAIN,
                             rowheight=25)
        self.style.configure("Treeview.Heading", 
                             background=COLOR_BG, 
                             foreground=COLOR_FG, 
                             font=FONT_BOLD)
        self.style.map("Treeview", background=[("selected", COLOR_ACCENT)])

        # --- UI LAYOUT ---
        
        # 1. Верхня панель інструментів (Toolbar)
        toolbar = ttk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=10, pady=10)

        # Використовуємо символи Unicode замість тексту для кнопок
        ttk.Button(toolbar, text="➕ Нове завдання", command=self.new_note).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="❌ Видалити", command=self.delete_note).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="💾 Зберегти", command=self.save_current_note).pack(side=tk.RIGHT, padx=2)

        # 2. Основна зона (Splitter)
        self.paned_window = tk.PanedWindow(root, orient=tk.VERTICAL, bg=COLOR_BG, sashwidth=4)
        self.paned_window.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        # --- Верхня частина: Таблиця (Treeview) ---
        list_frame = ttk.Frame(self.paned_window)
        self.paned_window.add(list_frame, height=250)

        # Налаштування колонок
        columns = ("status", "time", "title")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        
        self.tree.heading("status", text="Стан")
        self.tree.column("status", width=50, anchor="center")
        
        self.tree.heading("time", text="Час")
        self.tree.column("time", width=60, anchor="center")
        
        self.tree.heading("title", text="Завдання")
        self.tree.column("title", anchor="w")

        # Скролбар для таблиці
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree.bind("<<TreeviewSelect>>", self.on_select_note)

        # --- Нижня частина: Редактор ---
        editor_frame = ttk.LabelFrame(self.paned_window, text=" Деталі завдання ", padding=10)
        self.paned_window.add(editor_frame)

        # Рядок заголовка і часу
        header_row = ttk.Frame(editor_frame)
        header_row.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(header_row, text="Назва:").pack(side=tk.LEFT)
        self.entry_title = tk.Entry(header_row, bg=COLOR_FIELD_BG, fg=COLOR_FG, insertbackground="white", font=FONT_BOLD, relief="flat")
        self.entry_title.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        ttk.Label(header_row, text="⏰:").pack(side=tk.LEFT)
        self.entry_time = tk.Entry(header_row, width=6, bg=COLOR_FIELD_BG, fg=COLOR_FG, insertbackground="white", font=FONT_MAIN, relief="flat")
        self.entry_time.pack(side=tk.LEFT)

        # Текстове поле
        self.text_content = tk.Text(editor_frame, bg=COLOR_FIELD_BG, fg=COLOR_FG, insertbackground="white", font=FONT_MAIN, relief="flat", height=10)
        self.text_content.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Статус бар / Кнопка виконання
        bottom_bar = ttk.Frame(editor_frame)
        bottom_bar.pack(fill=tk.X)
        
        self.btn_done = tk.Button(bottom_bar, text="Позначити виконаним", command=self.toggle_done, 
                                  bg=COLOR_FIELD_BG, fg=COLOR_FG, activebackground=COLOR_ACCENT, relief="groove")
        self.btn_done.pack(side=tk.RIGHT, fill=tk.X)

        self.current_note_index = None
        self.refresh_list()

        # Background threads
        self.stop_threads = False
        self.reminder_thread = threading.Thread(target=self.check_reminders_loop)
        self.reminder_thread.daemon = True
        self.reminder_thread.start()

    # --- LOGIC METHODS (Майже без змін, адаптовано під Treeview) ---

    def new_note(self):
        self.current_note_index = None
        self.tree.selection_remove(self.tree.selection())
        self.entry_title.delete(0, tk.END)
        self.text_content.delete("1.0", tk.END)
        self.entry_time.delete(0, tk.END)
        self.btn_done.config(text="Позначити виконаним", bg=COLOR_FIELD_BG)

    def save_current_note(self):
        title = self.entry_title.get()
        content = self.text_content.get("1.0", tk.END).strip()
        time_str = self.entry_time.get().strip()
        
        if not title:
            messagebox.showwarning("Увага", "Введіть назву завдання!")
            return

        if time_str and len(time_str) == 5:
            try:
                datetime.datetime.strptime(time_str, "%H:%M")
            except ValueError:
                messagebox.showerror("Помилка", "Формат часу: HH:MM")
                return
        else:
            time_str = None

        note = Note(title, content, is_done=False, reminder_time=time_str)

        if self.current_note_index is not None:
            note.is_done = self.notes[self.current_note_index].is_done
            self.notes[self.current_note_index] = note
        else:
            self.notes.append(note)

        self.save_to_file()
        self.refresh_list()
        
        # Відновлюємо вибір у списку після збереження
        if self.current_note_index is not None:
            # Знаходимо ID елемента у Treeview
             child_id = self.tree.get_children()[self.current_note_index]
             self.tree.selection_set(child_id)
        else:
            self.new_note()

    def delete_note(self):
        selected = self.tree.selection()
        if selected:
            # Treeview повертає ID, треба знайти індекс
            index = self.tree.index(selected[0])
            del self.notes[index]
            self.save_to_file()
            self.refresh_list()
            self.new_note()

    def toggle_done(self):
        if self.current_note_index is not None:
            note = self.notes[self.current_note_index]
            note.is_done = not note.is_done
            self.save_to_file()
            self.refresh_list()
            # Оновлюємо вибір, щоб підтягнути зміни у UI
            child_id = self.tree.get_children()[self.current_note_index]
            self.tree.selection_set(child_id)
            self.on_select_note(None) # Force UI update

    def on_select_note(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        
        index = self.tree.index(selected[0])
        self.current_note_index = index
        note = self.notes[index]

        self.entry_title.delete(0, tk.END)
        self.entry_title.insert(0, note.title)
        
        self.text_content.delete("1.0", tk.END)
        self.text_content.insert("1.0", note.content)

        self.entry_time.delete(0, tk.END)
        if note.reminder_time:
            self.entry_time.insert(0, note.reminder_time)

        if note.is_done:
            self.btn_done.config(text="↩️ Повернути в роботу", bg="#2e4c3b") # Зеленуватий відтінок
        else:
            self.btn_done.config(text="✅ Виконано", bg=COLOR_FIELD_BG)

    def refresh_list(self):
        # Очищення Treeview
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        for note in self.notes:
            status_icon = "✔" if note.is_done else "⬤"
            time_lbl = note.reminder_time if note.reminder_time else "--:--"
            
            # Вставляємо рядок
            item_id = self.tree.insert("", tk.END, values=(status_icon, time_lbl, note.title))
            
            # Якщо виконано - змінюємо колір тексту в рядку (теги)
            if note.is_done:
                self.tree.item(item_id, tags=("done",))
        
        # Налаштування тегу для "сірого" тексту виконаних завдань
        self.tree.tag_configure("done", foreground="#666666")

    def save_to_file(self):
        data = [note.to_dict() for note in self.notes]
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    def load_notes(self):
        if os.path.exists(DB_FILE):
            try:
                with open(DB_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.notes = [Note.from_dict(item) for item in data]
            except:
                self.notes = []

    def check_reminders_loop(self):
        while not self.stop_threads:
            now = datetime.datetime.now().strftime("%H:%M")
            for note in self.notes:
                if note.reminder_time == now and not note.is_done:
                    self.root.after(0, lambda n=note: messagebox.showinfo(
                        "Нагадування", f"Час настав: {n.title}"
                    ))
            time.sleep(60)

if __name__ == "__main__":
    root = tk.Tk()
    # Спробуємо налаштувати іконку вікна, якщо є (необов'язково)
    # root.iconbitmap('icon.ico') 
    app = ModernNotesApp(root)
    root.mainloop()