# Voice Desktop Navigator

Voice Desktop Navigator is a Windows app that opens programs, folders and websites, and searches Google, when you speak to it. The window is called **Voice Navigator**. Start each command with **"Hey Friday"**, for example *"Hey Friday, open YouTube"*. The app runs the command, shows what it heard and answers out loud.

This is an individual Human-Computer Interaction capstone project at the University of Nebraska at Omaha (Fall 2026). The design aims to always show what the app is doing, help you avoid and fix mistakes, and make voice commands easy to use.

![Voice Navigator listening for the activation phrase](screenshots/01_startup_listening.png)

## What was built at each milestone

### Milestone 1: basic voice navigation (October 2026)

- Drew a low-fidelity sketch of the window with mini specs for each part: the title, a how-to-use label, a **Start Listening** button, a status label, a label for the words the app heard and a label for what it did. The sketch also planned later features: starting with Windows, hiding in the system tray and waiting for an activation phrase.
- Completed the Real Python speech recognition tutorial and wrote `test_mic.py` (in `Tutorials/`). It adjusts for background noise, records speech, turns it into text with Google speech recognition and handles errors.
- Built the first prototype: a 600 x 400 window titled "Voice Desktop Navigation". Each click on Start Listening listened once, then the window showed the status, the words it heard and what it did.
- Supported three commands that had to be said exactly: "open chrome", "open file explorer" and "open downloads".

### Milestone 2: refined prototype (2 November 2026)

- No more Start Listening button. The app listens all the time and acts when you say **"Hey Friday"** followed by a command.
- Commands can be said in different ways, for example with "open", "launch", "bring up" or "find", or as a question: "Could you open my Downloads folder?"
- More commands: open Chrome, File Explorer, Downloads, YouTube and Google, and search Google for a topic.
- The app answers out loud in a female Windows voice when a command works or something goes wrong.
- New dark design: a coloured dot and status text that show when the app is listening, a Pause/Resume Listening button, a box for the last command, a box for the app's response and a history of what has been done.
- Minimising hides the app in the system tray. From there, **Show Voice Navigator** brings it back and **Exit** closes it.
- Added `requirements.txt`, and wrote up the app's purpose with three use cases: opening the Downloads folder, searching for campus accessibility guidelines, and pausing the microphone in a shared space.

### Milestone 3: progress and test plan (16 November 2026)

- Replaced the last-command and response boxes with a history that highlights the newest command and result in colour. Added a list of the available commands that opens and closes with a click. Made the window larger.
- Wrote a usability test plan. It checks whether a new user, without instructions, can start the app with "Hey Friday", find the list of commands and control the microphone. One person does four tasks while thinking aloud: open the Downloads folder, search for campus accessibility guidelines, pause and resume the app, and hide the app and bring it back. The test takes 10-15 minutes at home in a quiet room. I run the test and take notes on whether each task was finished, how much help was needed, and any mistakes or confusion. Afterwards, I ask what was easy, hard or confusing.

### Final milestone: fixes, testing and documents (7 December 2026)

- Fixed 17 bugs, including:
  - Common phrases that failed, such as "show my files", "launch Google Chrome" (it searched for "chrome") and "search for" with no topic.
  - "Open Chrome" said it worked even when Chrome was not installed.
  - A slow network was reported as a microphone problem and could freeze speech recognition.
  - With no internet, the app spoke the network error after every phrase.
  - The status said "Listening" while listening was paused.
- Saying "Hey Friday" on its own now asks for the command and waits 8 seconds for it.
- Each result is labelled in words ("✓ Done" or "⚠ Not completed"), not only by colour. A hint under the status line says what to do when the microphone is missing, the internet is down or listening is paused.
- Fixed the library versions, and added a one-click `run.bat` launcher and a `.gitignore`.
- Wrote the final report, final status report, usability test materials and video scripts.

## Features

- **Always listening, but only acts on "Hey Friday".** The app listens in the background and ignores speech that doesn't start with "Hey Friday", so nearby conversation doesn't set it off.
- **Two ways to give a command.** Say "Hey Friday" and the command together. Or say "Hey Friday", wait for *Heard "Hey Friday" - say your command*, then say the command within 8 seconds.
- **Six commands**, each of which you can say in several ways: open Chrome, File Explorer, Downloads, YouTube or Google, and search Google.
- **Shows and says what happened.** A status line (words and a coloured dot), a hint with the next step, an activity history marked "✓ Done" or "⚠ Not completed", and a spoken reply.
- **Clear error messages** when a command isn't supported or wasn't understood, the microphone is missing, there is no internet, or a program won't open.
- **You stay in control.** Pause Listening turns the microphone off. Resume Listening turns it back on. Minimising hides the window in the system tray.
- **Command guide.** Click *Supported commands & Hey Friday activation* to see what you can say.

## Installation

### Quick start

Double-click **`run.bat`**. The first time, it creates a `.venv` folder with its own copy of Python 3.13 (a virtual environment), installs the libraries the app needs, and starts the app. After that, it starts the app straight away.

### Step by step

1. Install Python 3.13 from <https://www.python.org/downloads/>. In the installer, tick **Add python.exe to PATH** and keep the **py launcher** option.
2. Open Command Prompt or PowerShell in the project folder and create the virtual environment:

   ```
   py -3.13 -m venv .venv
   ```

3. Install the libraries:

   ```
   .venv\Scripts\python.exe -m pip install --upgrade pip
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   This installs SpeechRecognition and PyAudio (to hear you), pyttsx3 (to speak), and pystray and Pillow (for the tray icon).

4. Start the app:

   ```
   .venv\Scripts\python.exe app.py
   ```

You can also turn on the virtual environment first with `.venv\Scripts\activate.bat` in Command Prompt. PowerShell may block `.venv\Scripts\Activate.ps1`. Running `.venv\Scripts\python.exe` directly, as shown above, avoids this.

## How to use it

1. Start the app. The status goes from *Starting microphone...* to *Calibrating microphone...* to **Listening for "Hey Friday"**.
2. Say **"Hey Friday"** and a command, for example *"Hey Friday, open Downloads"*.
3. Watch the status line and the activity history. The status shows *Processing command...*, then *Speaking response...* while the app reads out the result. The history shows `You: open Downloads` and `✓ Done: Opening Downloads`.
4. Click **Pause Listening** when you don't want the microphone on. The status shows *Listening paused - microphone off* until you click **Resume Listening**.

The app ignores speech that doesn't start with "Hey Friday". Say "Hey Friday" before every command.

### Commands

| Say | What happens |
|---|---|
| "Hey Friday, open Chrome" | Starts Google Chrome |
| "Hey Friday, open File Explorer" | Opens File Explorer |
| "Hey Friday, open Downloads" | Opens your Downloads folder |
| "Hey Friday, open YouTube" | Opens youtube.com in your default browser |
| "Hey Friday, open Google" | Opens google.com in your default browser |
| "Hey Friday, search for *topic*" | Shows Google search results for the topic |

You can also say them in other ways, for example:

- *launch Chrome*, *start File Explorer*, *show my files*, *bring up YouTube*, *go to google.com*
- *could you open my Downloads folder, please*
- *look up chocolate cake recipes*, *find campus accessibility guidelines on Google*, *what is the capital of Nebraska*
- just the name: *"Hey Friday, YouTube"*

If you ask for something the app can't do, such as *"open Spotify"*, it tells you and lists what it can do. If you say "search for" with no topic, it asks what to search for.

### System tray

Minimising the window hides it in the system tray (the small icons next to the clock). Right-click the microphone icon and choose **Show Voice Navigator** to bring the window back, or **Exit** to close the app. The X button also closes the app.

## Known limitations

- Needs internet, because Google's free speech service turns speech into text. While the app is listening, everything the microphone picks up is sent to Google. The app checks for "Hey Friday" only after the text comes back. Use **Pause Listening** when you want privacy.
- How well it understands you depends on your microphone, background noise and accent. If it mishears "Hey Friday", it ignores the command.
- English only, Windows only, and only six commands.
- "Hey Friday" must come at the start of the phrase.
- The microphone is off while the app speaks, so you can't interrupt it.
- There is no keyboard shortcut for Pause. You can reach the button with Tab and press it with Space.
- YouTube, Google and searches open in your default browser, which may not be Chrome.
