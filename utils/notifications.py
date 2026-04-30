import subprocess

def notify_mac(title: str, message: str):
    """
    Triggers a native macOS slide-in toast notification using AppleScript (osascript).
    Uses subprocess to safely handle arguments and escapes double quotes for AppleScript.
    """
    # Escape double quotes for AppleScript string literals
    m_escaped = message.replace('"', '\\"')
    t_escaped = title.replace('"', '\\"')
    
    script = f'display notification "{m_escaped}" with title "{t_escaped}" sound name "Morse"'
    
    try:
        # Using subprocess.run avoids shell expansion issues with single quotes
        subprocess.run(["osascript", "-e", script], check=False)
    except Exception as e:
        print(f"Failed to send notification: {e}")
