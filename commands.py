import os
import re
import shutil
import subprocess
import webbrowser
import winreg
from urllib.parse import quote_plus


WAKE_PHRASE = re.compile(r"^\s*hey[\s,]+friday\b[\s,.:;!?-]*", re.IGNORECASE)
POLITE_PHRASES = (
    "hey friday", "can you", "could you", "would you", "will you",
    "can we", "could we", "would you mind", "please", "i want you to",
    "i want to", "i need you to", "i need to", "i would like you to",
    "i would like to", "i'd like you to", "i'd like to", "just"
)
# Longest phrases first so "would you mind" wins over "would you"; any order is stripped.
POLITE_PREFIX = re.compile(
    r"^(?:(?:"
    + "|".join(sorted(map(re.escape, POLITE_PHRASES), key=len, reverse=True))
    + r")\b\s*)+",
    re.IGNORECASE
)
POLITE_SUFFIX = re.compile(r"(?:\s+(?:please|for me|thanks|thank you|now))+$", re.I)
OPEN_ACTION = re.compile(
    r"\b(?:open(?:ing)?(?: up)?|launch(?:ing)?|start(?:ing)?|run(?:ning)?|"
    r"show(?:ing)?(?: me)?|bring(?:ing)? up|pull(?:ing)? up|go to|visit|"
    r"navigate to|take me to|switch to|use)\b",
    re.IGNORECASE
)
# Anchored so "launch google chrome" is not mistaken for a search for "chrome".
SEARCH_PATTERNS = (
    re.compile(r"^search(?:\s+(?:on\s+)?(?:google|the web|online))?(?:\s+for)?\s+(.+)$", re.I),
    re.compile(r"^(?:look up|look for|search up|find)(?:\s+me)?(?:\s+for)?\s+(.+)$", re.I),
    re.compile(r"^google\s+(?:for\s+)?(.+)$", re.I),
    re.compile(r"^what(?:\s+is|'s)\s+(.+)$", re.I),
    re.compile(r"^tell me about\s+(.+)$", re.I),
)
SEARCH_VERB = re.compile(r"^(?:search|look up|look for|find|google|what is|what's|tell me about)\b", re.I)
EMPTY_QUERIES = {"", "for", "it", "something", "google", "the web", "online"}
TARGETS = (
    ("chrome", ("google chrome", "chrome", "chrome browser", "web browser", "browser")),
    ("file explorer", ("file explorer", "explorer", "windows explorer", "file manager", "files")),
    ("downloads", ("downloads", "download", "download folder", "downloads folder")),
    ("youtube", ("youtube", "youtube website", "youtube.com", "www.youtube.com")),
    ("google", ("google", "google website", "google home page", "google.com", "www.google.com")),
)
TARGET_NAMES = {
    "chrome": "Chrome", "file explorer": "File Explorer", "downloads": "Downloads",
    "youtube": "YouTube", "google": "Google",
}
WEBSITES = {"youtube": "https://www.youtube.com", "google": "https://www.google.com"}
SEARCH_URL = "https://www.google.com/search?q="
CHROME_APP_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
SUPPORTED = "I can open Chrome, File Explorer, Downloads, YouTube, or Google, or search Google."
BROWSER_ERROR = (
    "I couldn't open your web browser. Check that a default browser is set "
    "in Windows Settings, then try again."
)


def split_wake_phrase(text):
    """Return (activated, command): whether speech starts with "Hey Friday", and the rest."""
    match = WAKE_PHRASE.match(text)
    if not match:
        return False, text.strip()
    return True, text[match.end():].strip()


def find_chrome():
    """Return the Chrome executable path, or None if Chrome is not installed."""
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(hive, CHROME_APP_PATH).strip('"')
        except OSError:
            continue
        if os.path.isfile(path):
            return path
    return shutil.which("chrome")


def _clean_command(command):
    # Keep symbols that matter in searches ("C++", "C#", "youtube.com").
    text = re.sub(r"[^\w\s'+#&%.-]", " ", str(command), flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = POLITE_PREFIX.sub("", text)
    return POLITE_SUFFIX.sub("", text).strip(" .")


def _search_query(command):
    """Return the search topic, "" if a search has no topic, or None if not a search."""
    for pattern in SEARCH_PATTERNS:
        match = pattern.search(command)
        if match:
            query = re.sub(
                r"\s+(?:on google|on the web|online)$", "", match.group(1), flags=re.I
            ).strip(" '\"")
            return "" if query.lower() in EMPTY_QUERIES else query
    return "" if SEARCH_VERB.match(command) else None


def _target(name):
    name = re.sub(r"^(?:the|my|a|an)\s+", "", name.strip(), flags=re.I)
    name = re.sub(r"\s+(?:app|application|website|webpage|page|folder)$", "", name, flags=re.I)
    name = name.strip().lower()
    for result, aliases in TARGETS:
        if name in aliases:
            return result
    return None


def _launch(target):
    """Open a supported target; return an error message, or None on success."""
    name = TARGET_NAMES[target]
    try:
        if target == "chrome":
            chrome = find_chrome()
            if chrome is None:
                return (
                    "I couldn't find Google Chrome on this computer. Install Chrome, "
                    "or say \"Hey Friday, open Google\" to use your default browser."
                )
            subprocess.Popen([chrome])
        elif target == "file explorer":
            subprocess.Popen(["explorer"])
        elif target == "downloads":
            # shell:Downloads follows the folder even if the user has moved it.
            subprocess.Popen(["explorer", "shell:Downloads"])
        elif not webbrowser.open(WEBSITES[target]):
            return BROWSER_ERROR
    except OSError:
        return f"Windows couldn't open {name}. Please try again, or open it manually."
    return None


def execute_command(command):
    """Interpret a natural phrasing and return (success, response)."""
    text = _clean_command(command)
    if not text:
        return False, f"I didn't hear a command. {SUPPORTED}"

    # A bare name such as "YouTube" or "Google Chrome" means open it.
    target = _target(text)
    if target is None:
        query = _search_query(text)
        if query is not None:
            if not query:
                return False, (
                    "What would you like me to search for? Say \"Hey Friday, "
                    "search for\" followed by your topic."
                )
            if not webbrowser.open(SEARCH_URL + quote_plus(query)):
                return False, BROWSER_ERROR
            return True, f"Searching Google for {query}"

        action = OPEN_ACTION.search(text)
        if not action:
            return False, f"Sorry, I didn't understand \"{text}\". {SUPPORTED}"
        spoken_target = text[action.end():].strip()
        if not spoken_target:
            return False, f"What would you like me to open? {SUPPORTED}"
        target = _target(spoken_target)
        if target is None:
            return False, f"Sorry, I can't open \"{spoken_target}\". {SUPPORTED}"

    error = _launch(target)
    if error:
        return False, error
    return True, f"Opening {TARGET_NAMES[target]}"
