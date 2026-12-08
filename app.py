import tkinter as tk
import speech_recognition as sr
import threading
import queue
import time

from datetime import datetime
from commands import execute_command, split_wake_phrase

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None
try:
    import pystray
    from PIL import Image, ImageDraw
except ImportError:
    pystray = None

# =====================================================
# CONFIGURATION
# =====================================================

BG = "#0B1220"
PANEL = "#111C2E"
BORDER = "#253650"

TEXT = "#E6EDF7"
MUTED = "#93A4BD"

ACCENT = "#647FF0"
GREEN = "#36C98F"
RED = "#FF6B75"
YELLOW = "#F0BB5E"

# After a bare "Hey Friday", the next phrase within this many seconds is the command.
FOLLOW_UP_SECONDS = 8
LISTENING_TEXT = "Listening for “Hey Friday”"
LISTENING_HINT = "Say “Hey Friday” and your command, for example “Hey Friday, open YouTube.”"
PAUSED_HINT = (
    "The microphone is off and voice commands are ignored. "
    "Click Resume Listening to turn it back on."
)
NETWORK_ERROR = (
    "Speech recognition is unavailable. Please check your internet "
    "connection. I will keep trying."
)
NETWORK_HINT = "Voice commands need an internet connection. Listening will continue."
MICROPHONE_HINT = (
    "Check that a microphone is connected and allowed in Windows Settings > "
    "Privacy & security > Microphone."
)

# =====================================================
# THREADING AND COMMUNICATION
# =====================================================

ui_queue = queue.Queue()
tts_queue = queue.Queue()

stop_event = threading.Event()
pause_event = threading.Event()
tts_pause_event = threading.Event()

tts_failed_event = threading.Event()
tts_lock = threading.Lock()
tray_ready_event = threading.Event()
tray_icon = None

listening_enabled = True

def post_ui(event, **data):
    """Send an event to the main Tkinter thread."""
    ui_queue.put((event, data))

def should_pause():
    return (
        stop_event.is_set()
        or pause_event.is_set()
        or tts_pause_event.is_set()
    )

def tray_icon_worker():
    global tray_icon
    if pystray is None:
        post_ui("notice", text="Install pystray and Pillow to use the system tray.")
        return
    image = Image.new("RGB", (64, 64), BG)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((24, 10, 40, 40), radius=8, fill=ACCENT)
    draw.arc((16, 22, 48, 50), 0, 180, fill=TEXT, width=4)
    draw.line((32, 49, 32, 57), fill=TEXT, width=4)
    draw.line((23, 57, 41, 57), fill=TEXT, width=4)
    menu = pystray.Menu(
        pystray.MenuItem("Show Voice Navigator", lambda icon, item: post_ui("restore")),
        pystray.MenuItem("Exit", lambda icon, item: post_ui("exit"))
    )
    tray_icon = pystray.Icon("Voice Navigator", image, "Voice Navigator", menu)

    def show_tray_icon(icon):
        icon.visible = True
        tray_ready_event.set()

    try:
        tray_icon.run(setup=show_tray_icon)
    except Exception as error:
        tray_ready_event.clear()
        post_ui("notice", text=f"System tray error: {error}")

# =====================================================
# TEXT TO SPEECH
# =====================================================

def queue_speech(message):
    """Queue a spoken response without blocking the UI; return False if speech is unavailable."""
    with tts_lock:
        if tts_failed_event.is_set():
            return False
        tts_pause_event.set()
        tts_queue.put(message)
        return True

def respond(message, success):
    """Show and speak the assistant's reply, then report what the microphone is doing."""
    post_ui("feedback", text=message, kind="success" if success else "error")
    if queue_speech(message):
        post_ui("status", text="Speaking response...", kind="speaking")
    else:
        post_ui("status", text=LISTENING_TEXT, kind="listening")

def configure_speech_engine(engine):
    engine.setProperty("rate", 180)
    engine.setProperty("volume", 0.9)
    voices = engine.getProperty("voices")
    female_voice = next(
        (
            voice for voice in voices
            if (getattr(voice, "gender", None) or "").lower() == "female"
        ),
        None
    )
    if female_voice is None:
        female_names = (
            "zira", "hazel", "aria", "ava", "jenny", "michelle",
            "sonia", "natasha", "heera", "susan", "samantha", "laura"
        )
        female_voice = next(
            (
                voice for voice in voices
                if any(
                    name in f"{voice.name or ''} {voice.id}".lower()
                    for name in female_names
                )
            ),
            None
        )
    if female_voice is None:
        post_ui("notice", text="No female speech voice was found; using the default voice.")
    else:
        engine.setProperty("voice", female_voice.id)
        post_ui(
            "notice",
            text=f"Using voice: {female_voice.name or female_voice.id}"
        )

def speech_output_worker():
    if pyttsx3 is None:
        with tts_lock:
            tts_failed_event.set()
        post_ui(
            "notice",
            text="Text-to-speech is unavailable. Install pyttsx3."
        )
        return
    engine = None
    pythoncom_module = None
    try:
        import pythoncom
        pythoncom_module = pythoncom
        pythoncom_module.CoInitialize()
    except ImportError:
        pass
    except Exception as error:
        post_ui("notice", text=f"Could not initialize speech thread: {error}")
    try:
        while not stop_event.is_set():
            try:
                message = tts_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            for attempt in range(2):
                try:
                    if engine is None:
                        engine = pyttsx3.init()
                        configure_speech_engine(engine)
                    engine.say(message)
                    engine.runAndWait()
                    break
                except Exception as error:
                    if engine is not None:
                        try:
                            engine.stop()
                        except Exception:
                            pass
                    engine = None
                    if attempt == 1:
                        post_ui("notice", text=f"Speech output error: {error}")
            try:
                tts_queue.task_done()
                with tts_lock:
                    if tts_queue.empty():
                        tts_pause_event.clear()
            except Exception as error:
                post_ui("notice", text=f"Speech queue error: {error}")
    finally:
        if engine:
            try:
                engine.stop()
            except Exception:
                pass
        if pythoncom_module:
            pythoncom_module.CoUninitialize()

# =====================================================
# VOICE RECOGNITION
# =====================================================

def voice_recognition_worker():
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True

    # A slightly longer pause helps keep "Hey Friday, [command]" together.
    recognizer.pause_threshold = 1.1
    # Without a limit, a stalled connection would freeze recognition indefinitely.
    recognizer.operation_timeout = 10
    microphone_error_announced = False
    network_error_announced = False
    command_deadline = 0.0
    while not stop_event.is_set():

        # Do not listen while paused or speaking.
        if should_pause():
            command_deadline = 0.0
            stop_event.wait(0.1)
            continue
        try:
            with sr.Microphone() as source:
                if should_pause():
                    continue
                post_ui(
                    "status",
                    text="Calibrating microphone...",
                    kind="starting"
                )
                recognizer.adjust_for_ambient_noise(
                    source,
                    duration=0.5
                )
                microphone_error_announced = False
                post_ui("status", text=LISTENING_TEXT, kind="listening")

                while not should_pause():
                    try:
                        audio = recognizer.listen(
                            source,
                            timeout=1,
                            phrase_time_limit=8
                        )
                    except sr.WaitTimeoutError:
                        # No speech detected. End an unanswered "Hey Friday" prompt.
                        if command_deadline and time.monotonic() > command_deadline:
                            command_deadline = 0.0
                            post_ui("status", text=LISTENING_TEXT, kind="listening")
                        continue
                    if should_pause():
                        continue
                    awaiting_command = time.monotonic() <= command_deadline
                    # Convert speech into text.
                    try:
                        text = recognizer.recognize_google(audio)
                    except sr.UnknownValueError:
                        # Unclear background sound is ignored, unless the user just said "Hey Friday".
                        if awaiting_command:
                            command_deadline = 0.0
                            respond(
                                "Sorry, I didn't catch that. Please say "
                                "“Hey Friday” and your command again.",
                                False
                            )
                        continue
                    except (sr.RequestError, OSError) as error:
                        # OSError covers a read timeout, which the library does not wrap.
                        if should_pause():
                            continue
                        command_deadline = 0.0
                        if network_error_announced:
                            post_ui(
                                "status",
                                text="Speech service unavailable - retrying",
                                kind="error",
                                hint=NETWORK_HINT
                            )
                        else:
                            network_error_announced = True
                            post_ui("debug", text=str(error))
                            respond(NETWORK_ERROR, False)
                        continue
                    if network_error_announced:
                        network_error_announced = False
                        post_ui("notice", text="Speech recognition is working again.")
                        post_ui("status", text=LISTENING_TEXT, kind="listening")
                    if should_pause():
                        continue

                    # Speech without "Hey Friday" is ignored, so nearby conversation
                    # cannot trigger actions.
                    activated, command = split_wake_phrase(text)
                    if not (activated or awaiting_command):
                        continue
                    command_deadline = 0.0
                    if not command:
                        command_deadline = time.monotonic() + FOLLOW_UP_SECONDS
                        post_ui(
                            "status",
                            text="Heard “Hey Friday” - say your command",
                            kind="processing",
                            hint="Say your command now, for example “open YouTube.”"
                        )
                        continue

                    post_ui(
                        "status",
                        text="Processing command...",
                        kind="processing"
                    )

                    # Display recognized command.
                    post_ui(
                        "recognized",
                        command=command
                    )

                    # Execute the desktop action.
                    try:
                        success, response = execute_command(command)
                    except Exception as error:
                        success = False
                        response = (
                            "I couldn't complete that action. "
                            "Please try again."
                        )
                        post_ui(
                            "debug",
                            text=str(error)
                        )

                    # Display and speak the result.
                    respond(response, success)
        except Exception as error:
            if stop_event.is_set():
                break

            # Avoid repeatedly announcing the same microphone error.
            if not microphone_error_announced:
                if isinstance(error, AttributeError):
                    # SpeechRecognition raises AttributeError when PyAudio is missing.
                    message = (
                        "Microphone support is not installed. Please reinstall "
                        "the requirements as described in the README."
                    )
                else:
                    message = (
                        "I couldn't access the microphone. "
                        "Please check your microphone connection "
                        "and Windows microphone permissions."
                    )
                post_ui(
                    "feedback",
                    text=message,
                    kind="error"
                )
                post_ui(
                    "debug",
                    text=str(error)
                )
                queue_speech(message)
                microphone_error_announced = True
            post_ui(
                "status",
                text="Microphone unavailable - retrying",
                kind="error",
                hint=MICROPHONE_HINT
            )
            stop_event.wait(3)

# =====================================================
# UI FUNCTIONS
# =====================================================

STATUS_COLORS = {
    "listening": GREEN,
    "processing": ACCENT,
    "starting": YELLOW,
    "speaking": ACCENT,
    "paused": MUTED,
    "error": RED,
    "success": GREEN
}

def set_status(message, kind="listening"):
    color = STATUS_COLORS.get(kind, MUTED)
    status_label.config(
        text=message,
        fg=color
    )
    status_dot.itemconfig(
        status_dot_id,
        fill=color
    )

def add_activity(message, kind="system"):
    timestamp = datetime.now().strftime("%H:%M:%S")
    activity_log.config(state="normal")
    # Keep the latest command and its response highlighted together.
    # A new command starts a fresh pair; notices leave that pair unchanged.
    if kind == "command":
        previous_tags = ("command", "response", "error")
    elif kind in ("response", "error"):
        previous_tags = ("response", "error")
    else:
        previous_tags = ()
    for tag in previous_tags:
        activity_log.tag_remove(tag, "1.0", "end")
    activity_log.insert("end", f"{timestamp}  ", "timestamp")
    activity_log.insert("end", f"{message}\n", kind)
    activity_log.see("end-2c")  # the newest entry, not the blank line after it
    activity_log.config(state="disabled")

def toggle_listening():
    global listening_enabled
    if listening_enabled:
        listening_enabled = False
        pause_event.set()
        toggle_button.config(
            text="Resume Listening",
            bg=GREEN,
            activebackground="#279F72"
        )
        set_status("Listening paused - microphone off", "paused")
        status_hint.config(text=PAUSED_HINT)
        add_activity("Listening paused.")
    else:
        listening_enabled = True
        pause_event.clear()
        toggle_button.config(
            text="Pause Listening",
            bg=ACCENT,
            activebackground="#5069D4"
        )
        set_status("Starting microphone...", "starting")
        status_hint.config(text=LISTENING_HINT)
        add_activity("Listening resumed.")

# =====================================================
# UI EVENT PROCESSING
# =====================================================

def process_ui_events():
    global ui_events_job
    try:
        while True:
            event, data = ui_queue.get_nowait()
            if event == "status":
                # A late update from the voice thread must not hide the paused state.
                if not listening_enabled:
                    continue
                set_status(
                    data["text"],
                    data.get("kind", "listening")
                )
                if "hint" in data:
                    status_hint.config(text=data["hint"])
                elif data.get("kind") == "listening":
                    status_hint.config(text=LISTENING_HINT)
            elif event == "restore":
                root.deiconify()
                root.state("normal")
                root.lift()
                root.focus_force()
            elif event == "exit":
                on_close()
                return
            elif event == "recognized":
                command = data["command"]
                add_activity(f"You: {command}", "command")
            elif event == "feedback":
                message = data["text"]
                kind = data["kind"]
                # Words as well as colour show whether the action worked.
                if kind == "success":
                    add_activity(f"✓ Done: {message}", "response")
                else:
                    add_activity(f"⚠ Not completed: {message}", "error")
            elif event == "notice":
                add_activity(f"Notice: {data['text']}")
            elif event == "debug":
                add_activity(f"Technical detail: {data['text']}")
    except queue.Empty:
        pass
    ui_events_job = root.after(100, process_ui_events)

# =====================================================
# MAIN WINDOW
# =====================================================

root = tk.Tk()

root.title("Voice Navigator")
root.geometry("900x860")
root.minsize(760, 700)

root.configure(bg=BG)

def on_window_unmap(event):
    if event.widget is root and root.state() == "iconic" and tray_ready_event.is_set():
        root.withdraw()

root.bind("<Unmap>", on_window_unmap)

# Main container
container = tk.Frame(
    root,
    bg=BG
)

container.pack(
    fill="both",
    expand=True,
    padx=30,
    pady=25
)
container.grid_columnconfigure(0, weight=1)
# Enough height for the last few history lines even when the command guide is open.
container.grid_rowconfigure(2, weight=1, minsize=190)

# =====================================================
# HEADER
# =====================================================

header = tk.Frame(
    container,
    bg=BG
)

header.grid(
    row=0, column=0, sticky="ew",
    pady=(0, 22)
)
title_label = tk.Label(
    header,
    text="Voice Navigator",
    font=("Segoe UI", 25, "bold"),
    fg=TEXT,
    bg=BG
)

title_label.pack(anchor="w")

# =====================================================
# MICROPHONE PANEL
# =====================================================

hero = tk.Frame(
    container,
    bg=PANEL,
    highlightbackground=BORDER,
    highlightthickness=1
)

hero.grid(
    row=1, column=0, sticky="ew",
    pady=(0, 18)
)
tk.Label(
    hero,
    text="VOICE CONTROL",
    font=("Segoe UI", 10, "bold"),
    fg=MUTED,
    bg=PANEL
).pack(
    anchor="w",
    padx=25,
    pady=(22, 15)
)
status_row = tk.Frame(
    hero,
    bg=PANEL
)

status_row.pack(
    anchor="center",
    pady=5
)
status_dot = tk.Canvas(
    status_row,
    width=18,
    height=18,
    bg=PANEL,
    highlightthickness=0
)

status_dot.pack(
    side="left",
    padx=(0, 10)
)

status_dot_id = status_dot.create_oval(
    3, 3, 15, 15,
    fill=YELLOW,
    outline=""
)
status_label = tk.Label(
    status_row,
    text="Starting microphone...",
    font=("Segoe UI", 19, "bold"),
    fg=YELLOW,
    bg=PANEL
)

status_label.pack(side="left")
status_hint = tk.Label(
    hero,
    text=LISTENING_HINT,
    font=("Segoe UI", 10),
    fg=MUTED,
    bg=PANEL
)

status_hint.pack(pady=(8, 20))
toggle_button = tk.Button(
    hero,
    text="Pause Listening",
    command=toggle_listening,
    font=("Segoe UI", 11, "bold"),
    fg="white",
    bg=ACCENT,
    activebackground="#5069D4",
    activeforeground="white",
    relief="flat",
    cursor="hand2",
    padx=35,
    pady=13
)

toggle_button.pack(pady=(0, 24))

# =====================================================
# COMMAND HELP
# =====================================================

help_panel = tk.Frame(
    container,
    bg=PANEL,
    highlightbackground=BORDER,
    highlightthickness=1
)
help_panel.grid(row=3, column=0, sticky="nsew", pady=(18, 0))
help_panel.grid_columnconfigure(0, weight=1)
help_panel.grid_rowconfigure(1, weight=1)
help_expanded = False


def toggle_command_help():
    global help_expanded
    help_expanded = not help_expanded
    if help_expanded:
        help_body.grid()
    else:
        help_body.grid_remove()
    # Give the expanded guide most of the remaining space, keeping history visible.
    container.grid_rowconfigure(
        2, uniform="lower_panels" if help_expanded else ""
    )
    container.grid_rowconfigure(
        3, weight=3 if help_expanded else 0,
        uniform="lower_panels" if help_expanded else ""
    )
    help_button.config(
        text=("▼" if help_expanded else "▶")
        + "  Supported commands & Hey Friday activation"
    )
    # Keep the newest history entries in view after the panel is resized.
    container.update_idletasks()
    activity_log.see("end-2c")


help_button = tk.Button(
    help_panel,
    text="▶  Supported commands & Hey Friday activation",
    command=toggle_command_help,
    font=("Segoe UI", 13, "bold"),
    fg=TEXT,
    bg=PANEL,
    activebackground=BORDER,
    activeforeground=TEXT,
    relief="flat",
    anchor="w",
    cursor="hand2",
    padx=22,
    pady=16
)
help_button.grid(row=0, column=0, sticky="ew")

help_body = tk.Frame(help_panel, bg=PANEL)
help_body.grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 18))
help_scrollbar = tk.Scrollbar(help_body, width=18)
help_scrollbar.pack(side="right", fill="y")
help_text = tk.Text(
    help_body,
    height=10,
    width=1,
    bg=PANEL,
    fg=TEXT,
    font=("Segoe UI", 12),
    relief="flat",
    wrap="word",
    padx=8,
    pady=8,
    spacing1=3,
    spacing3=5,
    yscrollcommand=help_scrollbar.set
)
help_text.pack(fill="both", expand=True)
help_scrollbar.config(command=help_text.yview)
help_text.tag_configure("heading", font=("Segoe UI", 13, "bold"), foreground=TEXT)
help_text.tag_configure("activation", font=("Segoe UI", 13, "bold"), foreground=GREEN)
help_text.insert("end", "Activate with your voice\n", "heading")
help_text.insert("end", 'Say "Hey Friday" + your command in one phrase.\n', "activation")
help_text.insert(
    "end",
    'Or say "Hey Friday", wait for "say your command", then say it.\n'
    'Listening must be enabled. Use Resume Listening if paused.\n'
    'Repeat "Hey Friday" before each command. Speech without it is ignored.\n\n'
)
help_text.insert("end", "Supported commands — try saying:\n", "heading")
help_text.insert(
    "end",
    '• Hey Friday, open Chrome\n'
    '• Hey Friday, open File Explorer\n'
    '• Hey Friday, open Downloads\n'
    '• Hey Friday, open YouTube\n'
    '• Hey Friday, open Google\n'
    '• Hey Friday, search for weather in Chicago\n\n'
    'You can also say "launch Chrome", "show my files", or '
    '"look up chocolate cake recipes" after "Hey Friday".'
)
help_text.config(state="disabled")
help_body.grid_remove()

# =====================================================
# ACTIVITY HISTORY
# =====================================================

activity_panel = tk.Frame(
    container,
    bg=PANEL,
    highlightbackground=BORDER,
    highlightthickness=1
)

activity_panel.grid(
    row=2, column=0, sticky="nsew"
)
tk.Label(
    activity_panel,
    text="ACTIVITY HISTORY",
    font=("Segoe UI", 10, "bold"),
    fg=MUTED,
    bg=PANEL
).pack(
    anchor="w",
    padx=20,
    pady=(17, 10)
)
log_container = tk.Frame(
    activity_panel,
    bg=PANEL
)

log_container.pack(
    fill="both",
    expand=True,
    padx=18,
    pady=(0, 18)
)
scrollbar = tk.Scrollbar(
    log_container
)

scrollbar.pack(
    side="right",
    fill="y"
)
activity_log = tk.Text(
    log_container,
    height=8,
    bg="#0A1220",
    fg=TEXT,
    font=("Segoe UI", 11),
    relief="flat",
    wrap="word",
    padx=12,
    pady=10,
    spacing1=3,
    spacing3=5,
    yscrollcommand=scrollbar.set,
    state="disabled"
)
activity_log.tag_configure("timestamp", foreground=MUTED)
activity_log.tag_configure("system", foreground=MUTED)
activity_log.tag_configure("command", foreground="#9BAEFF")
activity_log.tag_configure("response", foreground=GREEN)
activity_log.tag_configure("error", foreground=RED)

activity_log.pack(
    fill="both",
    expand=True
)

scrollbar.config(
    command=activity_log.yview
)

# =====================================================
# APPLICATION SHUTDOWN
# =====================================================

def on_close():
    stop_event.set()
    pause_event.set()
    tts_pause_event.set()
    if tray_icon is not None:
        try:
            tray_icon.stop()
        except Exception:
            pass
    root.after_cancel(ui_events_job)
    root.destroy()
root.protocol(
    "WM_DELETE_WINDOW",
    on_close
)

# =====================================================
# START BACKGROUND THREADS
# =====================================================

speech_thread = threading.Thread(
    target=speech_output_worker,
    daemon=True
)

voice_thread = threading.Thread(
    target=voice_recognition_worker,
    daemon=True
)

speech_thread.start()
voice_thread.start()
tray_thread = threading.Thread(target=tray_icon_worker, daemon=True)
tray_thread.start()

ui_events_job = root.after(100, process_ui_events)

add_activity("Voice Navigator started.")

root.mainloop()
