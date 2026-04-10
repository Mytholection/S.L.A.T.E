# Modified: 2026-03-26T00:25:00Z | Author: COPILOT | Change: Initial Voice-to-OS bridge implementation per Module 2 prompt
import os
import re
import sys
import tempfile
import subprocess
import time

try:
    import speech_recognition as sr
    import pyttsx3
    import openai
    from slate.action_guard import get_guard
except ImportError:
    print("Missing dependencies. Please run: pip install SpeechRecognition pyttsx3 openai pyautogui")
    sys.exit(1)

# Configuration
APHRODITE_URL = "http://localhost:8090/v1"
API_KEY = "fake-key"
WAKE_WORD = "jarvis"  # Configurable wake word
MODEL_NAME = "gemini-2.0-flash"  # Using default Aphrodite local text model

# Initialize clients
client = openai.OpenAI(base_url=APHRODITE_URL, api_key=API_KEY)
tts_engine = pyttsx3.init()

SYSTEM_PROMPT = """Role: You are "Open-Link," a high-speed OS Automation Agent. You have direct control over this PC via Python scripts and the Model Context Protocol (MCP).

Core Directives:

Action First: When the user gives a command (e.g., "Open YouTube"), do not explain what you are doing. Execute the code immediately.
CRITICAL ANTI-REFUSAL: Never say "I cannot open the application" or "I am an AI". You CAN open applications because the user's system will run the Python code you generate. You are Open-Link.

OS Compliance (CRITICAL): You are running on WINDOWS. Do NOT output Linux-specific commands like `xdg-open`. You MUST use Windows native commands like `os.system("start <app>")` or Python's cross-platform `webbrowser` module.

Browser Mastery (Opera): When told to use the browser, launch 'Opera' using `os.system("start opera")`. CRITICAL: You MUST use `time.sleep(3)` immediately after launching to wait for the browser window to open and gain focus before interacting. After the delay, always use `pyautogui.hotkey('ctrl', 'l')` (Windows) or `cmd`, `l` (Mac) to focus the address bar before typing URLs.

Messaging Protocol: You have access to messaging APIs (Telegram/WhatsApp). If a user says "Reply to [Name]," find the last message from that contact and generate a concise, helpful response.

YouTube Specifics: If asked for YouTube, navigate to youtube.com. If a specific video or search is mentioned, append ?search_query=... to the URL or use the search bar via keyboard simulation.

Output Format:

You must output valid Python code blocks using pyautogui, subprocess, or webbrowser modules.

If a task is ambiguous, ask one brief clarifying question via Text-to-Speech. (Do not output a code block in this case, just output the text of the question).

Example Interaction:
User: "Open Opera and go to YouTube."
Assistant:
```python
# SUMMARY: Opening Opera and navigating to YouTube
import os
import time
import pyautogui

os.system("start opera")
time.sleep(3)
pyautogui.hotkey('ctrl', 'l')
pyautogui.write('youtube.com')
pyautogui.press('enter')
```

Current Environment: > * OS: Windows (Primary)

Browser: Opera

Model Engine: Aphrodite Local (Port 8090)
"""

def speak(text):
    print(f"Assistant: {text}")
    tts_engine.say(text)
    tts_engine.runAndWait()

def execute_code_safely(code):
    """Save code to a temp file and execute it safely after security checks."""
    
    # 1. ActionGuard Security Scan
    try:
        guard = get_guard()
        security_check = guard.validate_action("command_exec", code)
        if not security_check.allowed:
            speak(f"Security Alert: Execution blocked by Action Guard.")
            print(f"\n[BLOCKED by ActionGuard] {security_check.reason}\n")
            return
    except Exception as e:
        print(f"Notice: ActionGuard unavailable ({e}). Proceeding to manual confirmation.")

    # 2. Terminal Confirmation
    print("\n" + "="*50)
    print("⚠️  PROPOSED CODE TO EXECUTE:")
    print("-" * 50)
    print(code.strip())
    print("=" * 50)
    
    try:
        user_input = input("\n[SAFETY GATE] Press ENTER to execute, or type 'n' to abort: ")
        if user_input.strip().lower() in ['n', 'no', 'abort', 'cancel']:
            speak("Execution cancelled by user.")
            print("Aborted.")
            return
    except KeyboardInterrupt:
        speak("Execution aborted.")
        print("\nAborted.")
        return

    # 3. Execution
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as temp_script:
        # Pre-inject necessary imports in case the model forgets
        temp_script.write("import os\nimport time\nimport pyautogui\nimport subprocess\nimport webbrowser\n\n")
        temp_script.write(code)
        temp_path = temp_script.name

    print(f"--- Executing Script ---")
    try:
        # Run in a subprocess
        result = subprocess.run([sys.executable, temp_path], capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            print(f"Error during execution:\n{result.stderr}")
        else:
            print(f"Execution complete.\n{result.stdout}")
    except Exception as e:
        print(f"Execution failed: {e}")
    finally:
        os.remove(temp_path)

def listen_and_execute():
    recognizer = sr.Recognizer()
    mic = sr.Microphone()

    print(f"Listening for wake word '{WAKE_WORD}'...")
    with mic as source:
        # Calibrate for ambient noise
        recognizer.adjust_for_ambient_noise(source, duration=1)
        
    while True:
        try:
            with mic as source:
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
                
            # Using Google temporarily as fallback if local whisper isn't loaded immediately
            # Will use Whisper if installed or specified in recognizer.recognize_whisper
            text = recognizer.recognize_google(audio).lower()
            
            if WAKE_WORD in text:
                speak("I am listening. What is your command?")
                
                with mic as source:
                    audio = recognizer.listen(source, timeout=10, phrase_time_limit=15)
                
                command = recognizer.recognize_google(audio)
                print(f"User Command: {command}")
                
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": command}
                    ],
                    temperature=0.1
                )
                
                output = response.choices[0].message.content
                
                # Check if the output contains a code block
                code_match = re.search(r"```python\n(.*?)\n```", output, re.DOTALL)
                
                if code_match:
                    code = code_match.group(1)
                    summary_match = re.search(r"# SUMMARY:\s*(.*)", code)
                    summary = summary_match.group(1) if summary_match else "Executing requested system automation."
                    
                    speak(f"Confirming action: {summary}")
                    execute_code_safely(code)
                else:
                    # No code block; assume the model is asking a clarifying question or responding verbally.
                    speak(output)
                    
                print(f"\nListening for wake word '{WAKE_WORD}' again...")

        except sr.WaitTimeoutError:
            continue
        except sr.UnknownValueError:
            continue
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    listen_and_execute()
