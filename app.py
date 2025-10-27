import os
import sys
import time
import shutil
import tempfile
import traceback
import re
import subprocess
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QProgressBar,
    QTextEdit, QFileDialog, QMessageBox, QComboBox,
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit
)
from PyQt6.QtCore import QThread, pyqtSignal
from yt_dlp import YoutubeDL

def sanitize_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

# ============ DIALOG PASSWORD ============
class PasswordDialog(QDialog):
    def __init__(self, correct_password):
        super().__init__()
        self.correct_password = correct_password
        self.setWindowTitle("🔒 Masukkan Password")
        self.resize(300, 120)

        layout = QFormLayout()
        self.setLayout(layout)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("Password:", self.password_input)

        buttons = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        self.button_box = QDialogButtonBox(buttons)
        layout.addRow(self.button_box)

        self.button_box.accepted.connect(self.check_password)
        self.button_box.rejected.connect(self.reject)

    def check_password(self):
        if self.password_input.text() == self.correct_password:
            self.accept()
        else:
            QMessageBox.critical(self, "Gagal", "Password salah!")
            self.reject()

# ============ THREAD DOWNLOAD ============
class DownloadThread(QThread):
    progress_signal = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    done_signal = pyqtSignal(bool)

    def __init__(self, url, outdir, quality):
        super().__init__()
        self.url = url
        self.outdir = outdir
        self.quality = quality

    def hook(self, d):
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '0.0%').strip('%')
            try:
                self.progress_signal.emit(int(float(percent)))
            except ValueError:
                self.progress_signal.emit(0.0)
        elif d['status'] == 'finished':
            self.log_signal.emit("🧩 Selesai mengunduh segmen, menunggu sebelum merge...")
            time.sleep(1.0)

    def run(self):
        try:
            self.log_signal.emit("🚀 Memulai proses unduhan...")
            ffmpeg_path = shutil.which("ffmpeg")
            if not ffmpeg_path:
                raise Exception("ffmpeg tidak ditemukan di PATH.")

            temp_dir = tempfile.mkdtemp()
            self.log_signal.emit(f"📂 Folder sementara: {temp_dir}")

            ydl_opts = {
                'format': 'bestvideo+bestaudio/best',
                'merge_output_format': 'mp4',
                'cookies': os.path.join(os.path.dirname(__file__), 'cookies.txt'),
                'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
                'ffmpeg_location': ffmpeg_path,
                'progress_hooks': [self.hook],
                'quiet': False,
                'postprocessors': [
                    {'key': 'FFmpegVideoConvertor', 'preferedformat': 'mp4'},
                    {'key': 'FFmpegVideoRemuxer', 'preferedformat': 'mp4'},
                ],
            }

            self.log_signal.emit("⬇️ Mengunduh video dan audio...")

            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=True)

            title = info.get('title', 'video')
            safe_title = sanitize_filename(title)
            downloads_dir = os.path.expanduser("~/Downloads")

            merged_file = None
            for f in os.listdir(temp_dir):
                if f.lower().endswith(('.mp4', '.mkv', '.webm')):
                    merged_file = os.path.join(temp_dir, f)
                    break

            if not merged_file:
                self.log_signal.emit("❌ Tidak menemukan file hasil unduhan di folder sementara.")
                self.done_signal.emit(False)
                return

            final_output = os.path.join(downloads_dir, f"{safe_title}.mp4")

            converted_output = final_output.replace(".mp4", "_aac.mp4")
            self.log_signal.emit("🎧 Mengonversi audio Opus → AAC... (ini bisa makan waktu beberapa detik)")
            
            ffmpeg_cmd = [
                ffmpeg_path,
                "-y",
                "-i", merged_file,
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                converted_output
            ]

            result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True)

            if result.returncode != 0:
                self.log_signal.emit(f"❌ FFmpeg gagal:\n{result.stderr}")
                raise Exception("Gagal konversi audio (lihat log FFmpeg di atas).")

            if not os.path.exists(converted_output):
                raise Exception("Gagal konversi audio (file AAC tidak ditemukan).")

            shutil.move(converted_output, final_output)
            self.log_signal.emit(f"✅ Selesai! Video tersimpan di:\n{final_output}")
            self.done_signal.emit(True)

        except Exception as e:
            self.log_signal.emit(f"❌ Error: {e}")
            self.log_signal.emit(traceback.format_exc())
            self.done_signal.emit(False)


# ============ APP UI ============
class YouTubeDownloader(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎬 YouTube HD Downloader")
        self.resize(520, 450)

        layout = QVBoxLayout()
        self.setLayout(layout)

        layout.addWidget(QLabel("Masukkan URL YouTube:"))
        self.url_input = QLineEdit()
        layout.addWidget(self.url_input)

        layout.addWidget(QLabel("Pilih Kualitas Video:"))
        self.quality_box = QComboBox()
        self.quality_box.addItems(["Best", "1080p", "720p", "480p", "360p", "Audio only (mp3)"])
        layout.addWidget(self.quality_box)

        hbox = QHBoxLayout()
        layout.addLayout(hbox)
        self.output_label = QLabel("Folder Output: -")
        self.choose_btn = QPushButton("Pilih Folder")
        self.choose_btn.clicked.connect(self.choose_folder)
        hbox.addWidget(self.output_label)
        hbox.addWidget(self.choose_btn)

        self.download_btn = QPushButton("⬇️ Download")
        self.download_btn.clicked.connect(self.start_download)
        layout.addWidget(self.download_btn)

        self.progress = QProgressBar()
        layout.addWidget(self.progress)

        layout.addWidget(QLabel("Log Proses:"))
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        layout.addWidget(self.log_area)

        self.output_dir = os.path.expanduser("~/Downloads")
        os.makedirs(self.output_dir, exist_ok=True)
        self.output_label.setText(f"Folder Output: {self.output_dir}")

    def log(self, text):
        self.log_area.append(text)
        print(text)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Pilih Folder Output")
        if folder:
            self.output_dir = folder
            self.output_label.setText(f"Folder Output: {folder}")

    def start_download(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Masukkan URL YouTube terlebih dahulu.")
            return

        quality = self.quality_box.currentText().lower()
        if "audio" in quality:
            quality = "audio"

        self.download_btn.setEnabled(False)
        self.progress.setValue(0)
        self.log_area.clear()
        self.log(f"🎯 URL: {url}")
        self.log(f"🎚️ Kualitas: {quality}")

        self.thread = DownloadThread(url, self.output_dir, quality)
        self.thread.progress_signal.connect(self.progress.setValue)
        self.thread.log_signal.connect(self.log)
        self.thread.done_signal.connect(self.download_done)
        self.thread.start()

    def download_done(self, success):
        self.download_btn.setEnabled(True)
        if success:
            QMessageBox.information(self, "Selesai", "Video berhasil diunduh!")
        else:
            QMessageBox.critical(self, "Gagal", "Terjadi kesalahan saat mengunduh video.")


# ============ MAIN ============
if __name__ == "__main__":
    app = QApplication(sys.argv)

    PASSWORD_APP = "watermarkraka"

    dialog = PasswordDialog(PASSWORD_APP)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        window = YouTubeDownloader()
        window.show()
        sys.exit(app.exec())
    else:
        print("❌ Akses ditolak: Password salah atau dibatalkan.")
        sys.exit()