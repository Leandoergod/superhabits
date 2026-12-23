# Demo: quote_check.py on a quote that is on the page and on one that is not.
# Needs network access: the script fetches https://example.com/ itself.
# Build with vhs from the repository root of a clean checkout:
#   vhs docs/demo.tape
Output docs/demo.gif

Set Shell "bash"
Set FontSize 16
Set Width 1200
Set Height 460
Set Padding 16
Set Framerate 10
Set TypingSpeed 10ms

# the first keystroke of a session can be lost: spend it on a throwaway key, then clear
Hide
Sleep 1s
Type "x"
Backspace
Ctrl+L
Sleep 500ms
Show

Type `python3 skills/quote-check/scripts/quote_check.py -u https://example.com/ -q "Example Domain"; echo "exit=$?"`
Sleep 300ms
Enter
Sleep 4s

Type `python3 skills/quote-check/scripts/quote_check.py -u https://example.com/ -q "Example Kingdom"; echo "exit=$?"`
Sleep 300ms
Enter
Sleep 6s
