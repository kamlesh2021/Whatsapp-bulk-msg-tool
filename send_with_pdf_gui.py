import os
import csv
from datetime import datetime
from dotenv import load_dotenv
from twilio.rest import Client
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from tkinter import Tk, filedialog, Button, Label, Text, Scrollbar, RIGHT, Y, END, StringVar
import threading
import sys

load_dotenv()

TWILIO_SID = os.getenv("TWILIO_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_FROM = os.getenv("TWILIO_FROM")

# Check environment variables
if not all([TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM]):
    print("Error: One or more Twilio environment variables are missing. Please check your .env file.")
    sys.exit(1)

client = Client(TWILIO_SID, TWILIO_TOKEN)

REQUIRED_COLUMNS = {"name", "phone", "due_date"}


def generate_pdf(name, due_date, filename):
    c = canvas.Canvas(filename, pagesize=A4)
    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(300, 780, "TAX RETURN REMINDER")
    c.setFont("Helvetica", 16)
    c.drawString(50, 700, f"Customer Name: {name}")
    c.drawString(50, 670, f"Due Date: {due_date}")
    c.save()

def send_whatsapp_with_pdf(csv_path, log_widget, file_label):
    os.makedirs("invoices", exist_ok=True)
    sent, failed, skipped = 0, 0, 0
    try:
        with open(csv_path, newline='', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            if not REQUIRED_COLUMNS.issubset(reader.fieldnames):
                log_widget.insert(END, f"❌ CSV missing required columns: {REQUIRED_COLUMNS - set(reader.fieldnames)}\n")
                return
            for row in reader:
                name = row.get('name', '').strip()
                phone = row.get('phone', '').strip()
                due_date = row.get('due_date', '').strip()
                if not name or not phone or not due_date:
                    log_widget.insert(END, f"❌ Skipped row with missing data: {row}\n")
                    skipped += 1
                    continue
                try:
                    if datetime.strptime(due_date, "%Y-%m-%d") < datetime.today():
                        log_widget.insert(END, f"⏭️ Skipped {name} ({phone}): Due date in past\n")
                        skipped += 1
                        continue
                    pdf_path = os.path.join("invoices", f"{name.replace(' ', '_')}_invoice.pdf")
                    generate_pdf(name, due_date, pdf_path)
                    message = client.messages.create(
                        from_=TWILIO_FROM,
                        to=f"whatsapp:{phone}",
                        body=f"Hi {name}, your tax return is due on {due_date}. Please see the attached reminder. (PDF generated locally)",
                        # media_url cannot be used for local files
                    )
                    log_widget.insert(END, f"✅ Sent to {name} ({phone})\n")
                    sent += 1
                except Exception as e:
                    log_widget.insert(END, f"❌ Failed for {name}: {e}\n")
                    failed += 1
    except Exception as e:
        log_widget.insert(END, f"❌ Error reading CSV: {e}\n")
        return
    log_widget.insert(END, f"\nSummary: Sent: {sent}, Failed: {failed}, Skipped: {skipped}\n")
    file_label.set("")

def select_file(file_label):
    file_path = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
    if file_path:
        file_label.set(f"Selected: {os.path.basename(file_path)}")
        # Run sending in a separate thread
        threading.Thread(target=send_whatsapp_with_pdf, args=(file_path, log_output, file_label), daemon=True).start()

# GUI
root = Tk()
root.title("WhatsApp Reminder Bot with PDF")
root.geometry("600x450")

Label(root, text="WhatsApp PDF Reminder Bot", font=("Arial", 16)).pack(pady=10)

selected_file_label = StringVar()
Label(root, textvariable=selected_file_label, font=("Arial", 10), fg="blue").pack()
Button(root, text="Select Customer CSV", command=lambda: select_file(selected_file_label), height=2, width=25).pack()

log_output = Text(root, height=15, width=70)
log_output.pack(pady=10)
scrollbar = Scrollbar(root, command=log_output.yview)
scrollbar.pack(side=RIGHT, fill=Y)
log_output.config(yscrollcommand=scrollbar.set)

root.mainloop()
