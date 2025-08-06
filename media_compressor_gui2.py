import os
import shutil
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD
import subprocess
from datetime import datetime

try:
    from PIL import Image
except ImportError:
    messagebox.showerror("Missing Dependency", "PIL/Pillow is required. Install with: pip install pillow")
    sys.exit(1)

try:
    import cv2
except ImportError:
    messagebox.showerror("Missing Dependency", "OpenCV is required. Install with: pip install opencv-python")
    sys.exit(1)

IMAGE_EXT = ['.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff']
VIDEO_EXT = ['.mp4', '.mov', '.mkv', '.avi', '.wmv', '.flv', '.m4v']
MAX_IMAGE_SIZE_MB = 3
MAX_VIDEO_RES = (1920, 1080)
MAX_VIDEO_BITRATE_MBPS = 6

class MediaCompressorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Media Compressor v2.0")
        self.root.geometry("900x800")
        self.root.configure(bg='#2b2b2b')
        self.root.minsize(800, 600)
        
        # Variables
        self.current_folder = tk.StringVar()
        self.is_processing = False
        self.processing_thread = None
        self.originals_folder = None
        
        # Configure styles
        self.setup_styles()
        
        # Create GUI
        self.create_widgets()
        
        # Enable drag and drop
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind('<<DropEnter>>', self.on_drag_enter)
        self.root.dnd_bind('<<DropLeave>>', self.on_drag_leave)
        self.root.dnd_bind('<<Drop>>', self.on_drop)
        
    def setup_styles(self):
        """Configure custom styles for the interface"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure colors
        style.configure('Title.TLabel', 
                       background='#2b2b2b', 
                       foreground='#ffffff', 
                       font=('Segoe UI', 16, 'bold'))
        
        style.configure('Subtitle.TLabel',
                       background='#2b2b2b',
                       foreground='#cccccc',
                       font=('Segoe UI', 10))
        
        style.configure('Status.TLabel',
                       background='#2b2b2b',
                       foreground='#4CAF50',
                       font=('Segoe UI', 9))
        
        style.configure('Custom.TButton',
                       font=('Segoe UI', 10),
                       padding=10)
        
    def create_widgets(self):
        """Create all GUI widgets"""
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        title_label = ttk.Label(main_frame, text="🎬 Media Compressor", style='Title.TLabel')
        title_label.pack(pady=(0, 10))
        
        subtitle_label = ttk.Label(main_frame, 
                                  text="Compress images and videos while preserving originals", 
                                  style='Subtitle.TLabel')
        subtitle_label.pack(pady=(0, 20))
        
        # Drag and drop area
        self.create_drop_area(main_frame)
        
        # Folder selection
        self.create_folder_selection(main_frame)
        
        # Settings frame
        self.create_settings_frame(main_frame)
        
        # Progress area
        self.create_progress_area(main_frame)
        
        # Control buttons
        self.create_control_buttons(main_frame)
        
        # Status bar
        self.create_status_bar(main_frame)
        
    def create_drop_area(self, parent):
        """Create drag and drop area"""
        drop_frame = ttk.LabelFrame(parent, text="📁 Drop Folder Here", padding=20)
        drop_frame.pack(fill=tk.X, pady=(0, 20))
        
        self.drop_label = ttk.Label(drop_frame, 
                                   text="Drag and drop a folder here\nor use the Browse button below",
                                   style='Subtitle.TLabel',
                                   anchor='center')
        self.drop_label.pack(expand=True)
        
    def create_folder_selection(self, parent):
        """Create folder selection widgets"""
        folder_frame = ttk.Frame(parent)
        folder_frame.pack(fill=tk.X, pady=(0, 20))
        
        ttk.Label(folder_frame, text="Selected Folder:", style='Subtitle.TLabel').pack(anchor=tk.W)
        
        path_frame = ttk.Frame(folder_frame)
        path_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.path_entry = ttk.Entry(path_frame, textvariable=self.current_folder, state='readonly')
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        self.browse_btn = ttk.Button(path_frame, text="Browse", command=self.browse_folder)
        self.browse_btn.pack(side=tk.RIGHT)
        
    def create_settings_frame(self, parent):
        """Create settings configuration"""
        settings_frame = ttk.LabelFrame(parent, text="⚙️ Settings", padding=15)
        settings_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Image settings
        img_frame = ttk.Frame(settings_frame)
        img_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(img_frame, text="Max Image Size (MB):").pack(side=tk.LEFT)
        self.img_size_var = tk.StringVar(value=str(MAX_IMAGE_SIZE_MB))
        img_spinbox = ttk.Spinbox(img_frame, from_=0.5, to=50, width=8, 
                                 textvariable=self.img_size_var, increment=0.5)
        img_spinbox.pack(side=tk.RIGHT)
        
        # Video settings
        vid_frame = ttk.Frame(settings_frame)
        vid_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(vid_frame, text="Max Video Resolution:").pack(side=tk.LEFT)
        self.vid_res_var = tk.StringVar(value="1920x1080")
        vid_combo = ttk.Combobox(vid_frame, textvariable=self.vid_res_var, 
                                values=["1280x720", "1920x1080", "2560x1440", "3840x2160"],
                                state='readonly', width=15)
        vid_combo.pack(side=tk.RIGHT)
        
        # Bitrate settings
        bitrate_frame = ttk.Frame(settings_frame)
        bitrate_frame.pack(fill=tk.X)
        
        ttk.Label(bitrate_frame, text="Max Video Bitrate (Mbps):").pack(side=tk.LEFT)
        self.bitrate_var = tk.StringVar(value=str(MAX_VIDEO_BITRATE_MBPS))
        bitrate_spinbox = ttk.Spinbox(bitrate_frame, from_=1, to=50, width=8,
                                     textvariable=self.bitrate_var, increment=1)
        bitrate_spinbox.pack(side=tk.RIGHT)
        
    def create_progress_area(self, parent):
        """Create progress tracking area"""
        progress_frame = ttk.LabelFrame(parent, text="📊 Progress", padding=15)
        progress_frame.pack(fill=tk.X, pady=(0, 20))  # Changed from fill=tk.BOTH, expand=True
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, 
                                           mode='determinate', length=300)
        self.progress_bar.pack(fill=tk.X, pady=(0, 10))
        
        # Status text area with scrollbar - fixed height
        text_frame = ttk.Frame(progress_frame)
        text_frame.pack(fill=tk.X, pady=(0, 10))  # Changed from fill=tk.BOTH, expand=True
        
        self.status_text = tk.Text(text_frame, height=8, bg='#1e1e1e', fg='#ffffff',  # Reduced height from 12 to 8
                                  font=('Consolas', 9), wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=scrollbar.set)
        
        self.status_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
    def create_control_buttons(self, parent):
        """Create control buttons"""
        # Make this section more prominent
        button_label = ttk.Label(parent, text="🎮 Controls", style='Subtitle.TLabel')
        button_label.pack(anchor=tk.W, pady=(0, 5))
        
        button_frame = ttk.Frame(parent, style='TFrame')
        button_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Left side buttons
        left_frame = ttk.Frame(button_frame)
        left_frame.pack(side=tk.LEFT)
        
        # Main action button - make it more prominent
        self.start_btn = ttk.Button(left_frame, text="🚀 Start Compression", 
                                   command=self.start_compression,
                                   width=20)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Stop button
        self.stop_btn = ttk.Button(left_frame, text="⏹️ Stop", 
                                  command=self.stop_compression, state='disabled',
                                  width=10)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Clear log button
        self.clear_log_btn = ttk.Button(left_frame, text="🗑️ Clear Log", 
                                       command=self.clear_log,
                                       width=12)
        self.clear_log_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Right side buttons
        right_frame = ttk.Frame(button_frame)
        right_frame.pack(side=tk.RIGHT)
        
        # Originals management buttons
        self.browse_originals_btn = ttk.Button(right_frame, text="📂 Browse Originals",
                                              command=self.browse_originals, state='disabled',
                                              width=18)
        self.browse_originals_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        self.delete_originals_btn = ttk.Button(right_frame, text="🗑️ Delete Originals",
                                              command=self.delete_originals, state='disabled',
                                              width=18)
        self.delete_originals_btn.pack(side=tk.RIGHT)
        
    def create_status_bar(self, parent):
        """Create status bar"""
        status_frame = ttk.Frame(parent)
        status_frame.pack(fill=tk.X)
        
        self.status_label = ttk.Label(status_frame, text="Ready to compress media files", 
                                     style='Status.TLabel')
        self.status_label.pack(side=tk.LEFT)
        
        # File count labels
        self.file_stats = ttk.Label(status_frame, text="", style='Subtitle.TLabel')
        self.file_stats.pack(side=tk.RIGHT)
        
    def on_drag_enter(self, event):
        """Handle drag enter event"""
        self.drop_label.configure(text="📁 Drop folder here!", foreground='#4CAF50')
        
    def on_drag_leave(self, event):
        """Handle drag leave event"""
        self.drop_label.configure(text="Drag and drop a folder here\nor use the Browse button below",
                                 foreground='#cccccc')
        
    def on_drop(self, event):
        """Handle file drop event"""
        files = self.root.tk.splitlist(event.data)
        if files:
            folder_path = files[0]
            if os.path.isdir(folder_path):
                self.current_folder.set(folder_path)
                self.log_message(f"✅ Folder selected: {folder_path}")
                self.drop_label.configure(text=f"📁 {os.path.basename(folder_path)}")
                self.scan_folder()
            else:
                self.log_message("❌ Please drop a folder, not a file")
        
    def browse_folder(self):
        """Open folder browser dialog"""
        folder = filedialog.askdirectory(title="Select folder to compress")
        if folder:
            self.current_folder.set(folder)
            self.log_message(f"✅ Folder selected: {folder}")
            self.drop_label.configure(text=f"📁 {os.path.basename(folder)}")
            self.scan_folder()
            
    def clear_log(self):
        """Clear the log text area"""
        self.status_text.delete(1.0, tk.END)
        self.log_message("📝 Log cleared")
        
    def scan_folder(self):
        """Scan folder for media files"""
        if not self.current_folder.get():
            return
            
        try:
            folder = self.current_folder.get()
            image_count = 0
            video_count = 0
            
            self.log_message(f"🔍 Scanning folder: {folder}")
            
            for root, _, files in os.walk(folder):
                for file in files:
                    ext = os.path.splitext(file)[1].lower()
                    if ext in IMAGE_EXT:
                        image_count += 1
                    elif ext in VIDEO_EXT:
                        video_count += 1
            
            total = image_count + video_count
            self.file_stats.configure(text=f"Found: {image_count} images, {video_count} videos ({total} total)")
            
            if total > 0:
                self.start_btn.configure(state='normal', text=f"🚀 Start Compression ({total} files)")
                self.log_message(f"✅ Ready to compress {total} files")
            else:
                self.start_btn.configure(state='disabled', text="🚀 Start Compression")
                self.log_message("ℹ️ No media files found in selected folder")
                
        except Exception as e:
            self.log_message(f"❌ Error scanning folder: {e}")
            self.start_btn.configure(state='disabled')
            
    def log_message(self, message):
        """Add message to status text area"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}\n"
        
        self.status_text.insert(tk.END, formatted_message)
        self.status_text.see(tk.END)
        self.root.update_idletasks()
        
    def update_status(self, message):
        """Update status bar"""
        self.status_label.configure(text=message)
        
    def start_compression(self):
        """Start compression process in separate thread"""
        if not self.current_folder.get():
            messagebox.showwarning("No Folder Selected", 
                                 "Please select a folder first by:\n"
                                 "• Dragging a folder onto the interface\n"
                                 "• Using the Browse button")
            return
            
        if self.is_processing:
            return
            
        # Ask for confirmation
        folder = self.current_folder.get()
        result = messagebox.askyesno("Start Compression", 
                                   f"Start compressing media files in:\n{folder}\n\n"
                                   f"Original files will be backed up safely.\n"
                                   f"Continue?")
        if not result:
            return
            
        self.is_processing = True
        self.start_btn.configure(state='disabled', text='⏳ Processing...')
        self.stop_btn.configure(state='normal')
        self.browse_btn.configure(state='disabled')
        
        # Clear previous logs
        self.status_text.delete(1.0, tk.END)
        self.log_message("🚀 Starting compression process...")
        
        # Start processing thread
        self.processing_thread = threading.Thread(target=self.compress_media, daemon=True)
        self.processing_thread.start()
        
    def stop_compression(self):
        """Stop compression process"""
        self.is_processing = False
        self.log_message("⚠️ Stopping compression...")
        self.update_status("Stopping...")
        
    def compress_image(self, path, output_path):
        """Compress a single image"""
        try:
            img = Image.open(path)
            img = img.convert("RGB")
            img.save(output_path, optimize=True, quality=85)
            return True
        except Exception as e:
            self.log_message(f"❌ Image compression failed for {os.path.basename(path)}: {e}")
            return False
            
    def compress_video(self, path, output_path):
        """Compress a single video"""
        try:
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                return False
                
            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            # Calculate new dimensions
            res_parts = self.vid_res_var.get().split('x')
            max_width, max_height = int(res_parts[0]), int(res_parts[1])
            
            new_width, new_height = width, height
            if width > max_width or height > max_height:
                aspect_ratio = width / height
                if width > height:
                    new_width = max_width
                    new_height = int(max_width / aspect_ratio)
                else:
                    new_height = max_height
                    new_width = int(max_height * aspect_ratio)
            
            # Create video writer
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(output_path, fourcc, fps, (new_width, new_height))
            
            if not out.isOpened():
                cap.release()
                return False
            
            frame_count = 0
            while self.is_processing:
                ret, frame = cap.read()
                if not ret:
                    break
                    
                if new_width != width or new_height != height:
                    frame = cv2.resize(frame, (new_width, new_height))
                
                out.write(frame)
                frame_count += 1
            
            cap.release()
            out.release()
            return frame_count > 0
            
        except Exception as e:
            self.log_message(f"❌ Video compression failed for {os.path.basename(path)}: {e}")
            return False
            
    def compress_media(self):
        """Main compression process"""
        try:
            folder = self.current_folder.get()
            
            # Create originals backup folder with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.originals_folder = os.path.join(folder, f"_originals_backup_{timestamp}")
            os.makedirs(self.originals_folder, exist_ok=True)
            
            self.log_message(f"📂 Created backup folder: {os.path.basename(self.originals_folder)}")
            
            # Get settings
            max_img_size = float(self.img_size_var.get())
            max_bitrate = float(self.bitrate_var.get())
            
            # Collect all media files
            media_files = []
            for root, _, files in os.walk(folder):
                if self.originals_folder in root:
                    continue
                    
                for file in files:
                    ext = os.path.splitext(file)[1].lower()
                    if ext in IMAGE_EXT or ext in VIDEO_EXT:
                        full_path = os.path.join(root, file)
                        rel_path = os.path.relpath(root, folder)
                        media_files.append((full_path, ext, file, rel_path))
            
            if not media_files:
                self.log_message("ℹ️ No media files found")
                return
                
            self.log_message(f"🔍 Found {len(media_files)} media files")
            processed_count = 0
            
            for i, (full_path, ext, file, rel_path) in enumerate(media_files):
                if not self.is_processing:
                    break
                    
                # Update progress
                progress = (i / len(media_files)) * 100
                self.progress_var.set(progress)
                self.update_status(f"Processing: {file}")
                
                try:
                    needs_compression = False
                    
                    # Check if file needs compression
                    if ext in IMAGE_EXT:
                        size_mb = os.path.getsize(full_path) / (1024 * 1024)
                        needs_compression = size_mb > max_img_size
                        
                    elif ext in VIDEO_EXT:
                        cap = cv2.VideoCapture(full_path)
                        if cap.isOpened():
                            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                            fps = cap.get(cv2.CAP_PROP_FPS)
                            frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                            cap.release()
                            
                            res_parts = self.vid_res_var.get().split('x')
                            max_width, max_height = int(res_parts[0]), int(res_parts[1])
                            
                            duration = frames / fps if fps > 0 else 0
                            file_size_mb = os.path.getsize(full_path) / (1024 * 1024)
                            bitrate_mbps = (file_size_mb * 8) / duration if duration > 0 else 0
                            
                            needs_compression = (width > max_width or height > max_height or 
                                               bitrate_mbps > max_bitrate)
                    
                    if not needs_compression:
                        self.log_message(f"⏩ {file} - already optimized")
                        continue
                    
                    # Create backup folder structure
                    backup_dir = os.path.join(self.originals_folder, rel_path)
                    os.makedirs(backup_dir, exist_ok=True)
                    backup_path = os.path.join(backup_dir, file)
                    
                    # Compress file
                    temp_path = full_path + ".temp"
                    success = False
                    
                    if ext in IMAGE_EXT:
                        temp_path += ".jpg"
                        self.log_message(f"🖼️ Compressing image: {file}")
                        success = self.compress_image(full_path, temp_path)
                        
                    elif ext in VIDEO_EXT:
                        temp_path += ".mp4"
                        self.log_message(f"🎬 Compressing video: {file}")
                        success = self.compress_video(full_path, temp_path)
                    
                    if success and os.path.exists(temp_path) and os.path.getsize(temp_path) > 0:
                        # Move original to backup
                        shutil.move(full_path, backup_path)
                        # Move compressed file to original location
                        shutil.move(temp_path, full_path)
                        processed_count += 1
                        
                        # Calculate compression ratio
                        original_size = os.path.getsize(backup_path) / (1024 * 1024)
                        new_size = os.path.getsize(full_path) / (1024 * 1024)
                        ratio = (1 - new_size / original_size) * 100 if original_size > 0 else 0
                        
                        self.log_message(f"✅ {file} - {original_size:.1f}MB → {new_size:.1f}MB ({ratio:.1f}% saved)")
                    else:
                        self.log_message(f"❌ Failed to compress: {file}")
                        if os.path.exists(temp_path):
                            os.remove(temp_path)
                            
                except Exception as e:
                    self.log_message(f"❌ Error processing {file}: {e}")
            
            # Final update
            self.progress_var.set(100)
            self.log_message(f"🎉 Compression complete! Processed {processed_count}/{len(media_files)} files")
            self.update_status("Compression complete!")
            
            # Enable originals management buttons
            self.browse_originals_btn.configure(state='normal')
            self.delete_originals_btn.configure(state='normal')
            
        except Exception as e:
            self.log_message(f"❌ Compression failed: {e}")
            
        finally:
            # Reset UI
            self.is_processing = False
            self.start_btn.configure(state='normal')
            self.stop_btn.configure(state='disabled')
            self.browse_btn.configure(state='normal')
            
    def browse_originals(self):
        """Open originals folder in file explorer"""
        if self.originals_folder and os.path.exists(self.originals_folder):
            try:
                if sys.platform == "win32":
                    os.startfile(self.originals_folder)
                elif sys.platform == "darwin":
                    subprocess.run(["open", self.originals_folder])
                else:
                    subprocess.run(["xdg-open", self.originals_folder])
            except Exception as e:
                self.log_message(f"❌ Could not open originals folder: {e}")
        else:
            messagebox.showwarning("No originals", "No originals folder found")
            
    def delete_originals(self):
        """Delete originals folder after confirmation"""
        if not self.originals_folder or not os.path.exists(self.originals_folder):
            messagebox.showwarning("No originals", "No originals folder found")
            return
            
        # Calculate folder size
        total_size = 0
        file_count = 0
        for root, _, files in os.walk(self.originals_folder):
            for file in files:
                total_size += os.path.getsize(os.path.join(root, file))
                file_count += 1
        
        size_mb = total_size / (1024 * 1024)
        
        result = messagebox.askyesno(
            "Delete Originals",
            f"Are you sure you want to delete the originals folder?\n\n"
            f"Folder: {os.path.basename(self.originals_folder)}\n"
            f"Files: {file_count}\n"
            f"Size: {size_mb:.1f} MB\n\n"
            f"This action cannot be undone!"
        )
        
        if result:
            try:
                shutil.rmtree(self.originals_folder)
                self.log_message(f"🗑️ Deleted originals folder ({size_mb:.1f} MB freed)")
                self.browse_originals_btn.configure(state='disabled')
                self.delete_originals_btn.configure(state='disabled')
                messagebox.showinfo("Deleted", f"Originals folder deleted.\n{size_mb:.1f} MB of space freed.")
            except Exception as e:
                self.log_message(f"❌ Could not delete originals folder: {e}")
                messagebox.showerror("Error", f"Could not delete originals folder:\n{e}")

def main():
    try:
        # Check if tkinterdnd2 is available
        import tkinterdnd2
    except ImportError:
        print("Installing required dependency: tkinterdnd2")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "tkinterdnd2"])
        import tkinterdnd2
    
    root = TkinterDnD.Tk()
    app = MediaCompressorGUI(root)
    
    # Center window on screen
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    root.mainloop()

if __name__ == "__main__":
    main()
